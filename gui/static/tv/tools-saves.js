/* Ferramentas de saves: nuvem, memory cards e saves do celular. */
import {api} from "./api.js";
import {$, actions, button, choice, confirmButton, heading, hint, row} from "./dom.js";
import {openTextEntry} from "./search.js";
import {toolStatus} from "./tools.js";
export async function toolCloudSaves(body) {
  let revision = 0, busy = false, showAll = false;
  const draw = async () => {
    const request = ++revision;
    body.replaceChildren(hint("Comparando saves com a nuvem… pode levar até meio minuto na primeira vez."));
    try {
      const status = await api("/api/cloud/saves/status" + (showAll ? "?all=1" : ""));
      if (request !== revision || !body.isConnected) return;
      if (!status.enabled) { body.replaceChildren(hint("Configure a nuvem para sincronizar saves.")); return; }
      body.replaceChildren(hint("Feche os emuladores. Saves são compartilhados; estados ficam separados por aparelho. Conflitos exigem escolha e a outra versão fica no histórico."),hint("Esquecer este save retira apenas o arquivo escolhido do uso em todos os aparelhos na próxima sincronização. Cópias antigas ficam no histórico; saves de outros jogos ficam."));
      const perform = async (url, data) => {
        if (busy) return; busy = true; body.querySelectorAll("button").forEach(b => b.disabled = true);
        try {
          const result = await api(url, data);
          if (result.ok === false || result.errors?.length) throw new Error(result.error || result.errors.map(e => `${e.path}: ${e.error}`).join("; "));
          if (!body.isConnected) return;
          toolStatus(result.conflicts?.length ? `${result.conflicts.length} conflito(s) ainda precisam de escolha.` : "Operação concluída. Versões anteriores preservadas.");
          await draw();
        } catch (e) { if (body.isConnected) { toolStatus(e.message, true); body.querySelectorAll("button").forEach(b => b.disabled = false); } }
        finally { busy = false; }
      };
      // Manifesto de outro aparelho ilegível: baixar e esquecer ficam bloqueados (revisão r1 #4).
      for (const u of status.unreadable || []) body.append(Object.assign(hint(`Manifesto de saves do ${u.device} ilegível (${u.group}): baixar e esquecer ficam bloqueados até ele ser lido.`), {className: "hint error"}));
      body.append(actions(button("Comparar novamente", draw), button(showAll ? "Mostrar só pendentes" : "Ver também saves em dia", () => { showAll = !showAll; draw(); }), button("Sincronizar sem resolver conflitos", () => perform("/api/cloud/saves/sync", {}))));
      if (!status.items?.length) body.append(hint("Saves em dia com a nuvem."));
      for (const item of status.items || []) {
        const box = document.createElement("section"); box.append(heading(item.path), hint(`${item.group || "saves"} · ${item.action === "conflict" ? "Conflito" : item.action}`));
        if (item.action === "conflict") {
          const choose = (choice, sha) => perform("/api/cloud/saves/resolve", {path: item.path, group: item.group || "saves", choice, ...(sha ? {sha} : {})});
          if (item.local) box.append(confirmButton("Manter deste PC", "Confirmar: manter deste PC", () => choose("local")));
          for (const [sha, devices] of Object.entries(item.heads || {})) box.append(confirmButton(`${item.deletedHeads?.includes(sha) ? "Usar exclusão confirmada" : "Usar da nuvem"}: ${devices.join(", ")} · ${sha.slice(0, 12)}`, "Confirmar: usar esta versão", () => choose("remote", sha)));
        }
        if (item.action !== "forget") box.append(confirmButton("Esquecer este save…", `Esquecer este save: ${item.path}`, () => perform("/api/cloud/saves/forget", {path:item.path, group:item.group || "saves", expectedLocal:item.local ?? null, expectedHeads:Object.keys(item.heads || {}), confirm:`Esquecer este save: ${item.path}`})));
        body.append(box);
      }
    } catch (e) { if (request === revision && body.isConnected) { body.replaceChildren(hint(e.message), button("Tentar novamente", draw));toolStatus(e.message, true); } }
  };
  await draw();
}
export async function toolMemcards(body) {
  body.replaceChildren(hint("Lendo os memory cards…"));
  const cards = await api("/api/memcards");
  const lists = Object.fromEntries(await Promise.all(cards.filter(c => c.tool_ok).map(async c => [c.key, await api(`/api/memcards/list/${encodeURIComponent(c.key)}`).then(d => d.items, e => ({error: e.message}))])));
  const refresh = () => toolMemcards(body);
  const sections = cards.map(card => {
    const box = document.createElement("section"); box.className = "panel";
    const file = Object.assign(document.createElement("input"), {type: "file", hidden: true});
    file.onchange = () => { const f = file.files[0]; if (!f) return; const reader = new FileReader();
      reader.onload = async () => { try { await api("/api/memcards/import", {key: card.key, filename: f.name, data: reader.result.split(",")[1]}); toolStatus(`Importado: ${f.name}`); refresh(); } catch (e) { toolStatus(e.message, true); } };
      reader.readAsDataURL(f); };
    box.append(heading(`${card.console} · ${card.label}`), file, actions(button("Importar save (arquivo)", () => file.click()),
      confirmButton("⊖ Tirar da lista", "Confirmar: só desregistrar", async () => { try { await api("/api/memcards/remove", {console: card.console.toLowerCase(), label: card.label}); refresh(); } catch (e) { toolStatus(e.message, true); } })));
    const items = lists[card.key];
    if (!card.tool_ok) box.append(hint(`Ferramenta ${card.console === "PS1" ? "ps1vmc-tool" : "ps2vmc-tool"} não encontrada no PATH.`));
    else if (!items || items.error) box.append(hint(`Não foi possível ler: ${items?.error || "falha"}`));
    else {
      const saves = items.filter(i => i.type !== "link");
      if (!saves.length) box.append(hint("Card vazio."));
      for (const item of saves) {
        const others = cards.filter(c => c.console === card.console && c.key !== card.key && c.tool_ok);
        box.append(row(`${item.name ? [item.name, item.raw_name !== item.name && item.raw_name].filter(Boolean).join(" · ") : `(desconhecido · ${item.raw_name})`} · ${item.type === "dir" ? `${item.size} arquivo(s)` : `${Math.round(item.size / 1024)} KB`}`,
          button("⬇ Exportar", async () => { try { const d = await api("/api/memcards/export", {key: card.key, item}); toolStatus(`Exportado: ${d.file}`); } catch (e) { toolStatus(e.message, true); } }),
          ...others.map(o => confirmButton(`↔ ${o.label}`, `Mover para ${o.label}?`, async () => { try { await api("/api/memcards/transfer", {src_key: card.key, dest_key: o.key, item}); toolStatus(`Transferido para ${o.label}.`); refresh(); } catch (e) { toolStatus(e.message, true); } })),
          confirmButton("Apagar", "Confirmar: apagar de vez", async () => { try { await api("/api/memcards/delete", {key: card.key, item}); toolStatus(`Apagado: ${item.name || item.raw_name}`); refresh(); } catch (e) { toolStatus(e.message, true); } })));
      }
    }
    return box;
  });
  const add = {console: "ps1", label: "", path: "", mode: "open"};
  const addBox = document.createElement("section"); addBox.className = "panel";
  const drawAdd = () => addBox.replaceChildren(heading("Adicionar card"),
    choice([["ps1", "PS1"], ["ps2", "PS2"]], add.console, v => add.console = v),
    actions(button(`Nome: ${add.label || "—"}`, () => openTextEntry("Nome do card (ex.: Slot 3)", add.label, v => { add.label = v; drawAdd(); })),
      button(`Arquivo: ${add.path || "—"}`, () => openTextEntry("Caminho do arquivo do card (~/Drive/Jogos/…)", add.path, v => { add.path = v; drawAdd(); }))),
    choice([["open", "Card existente"], ["create", "Criar em branco"]], add.mode, v => add.mode = v),
    actions(button("Adicionar card", async () => {
      if (!add.label || !add.path) return toolStatus("Informe o nome e o arquivo do card.", true);
      try { await api("/api/memcards/add", add); toolStatus(`Card adicionado: ${add.label}`); refresh(); } catch (e) { toolStatus(e.message, true); }
    })));
  drawAdd();
  body.replaceChildren(...(sections.length ? sections : [hint("Nenhum card configurado.")]), addBox);
}
export async function toolPhoneSaves(body) {
  body.replaceChildren(hint("Lendo os saves do PPSSPP no celular…"));
  const data = await api("/api/emu_saves/list/PSP");
  if (!data.android_ok) return body.replaceChildren(hint("Celular não conectado pelo cabo (adb). Conecte e abra de novo."), actions(button("Tentar de novo", () => toolPhoneSaves(body))));
  body.replaceChildren(hint("Saves do PSP no celular. “Baixar” copia para o PC; nada é apagado no celular."),
    ...(data.items.length ? data.items.map(item => {
      const r = row(`${item.name || `(desconhecido · ${item.raw_name})`} · ${item.in_pc ? "já no PC" : "só no celular"}`);
      if (!item.in_pc) r.append(button("⬇ Baixar para o PC", async () => { try { const d = await api("/api/emu_saves/pull", {emu: "PSP", item}); toolStatus(`Baixado: ${d.file}`); toolPhoneSaves(body); } catch (e) { toolStatus(e.message, true); } }));
      return r;
    }) : [hint("Nada encontrado no celular.")]));
}
