/* Mais › Saves (B2 do 1.1): a situação de cada jogo no PC, no celular e na nuvem, com conflito, histórico, restaurar e
   fixar no mesmo lugar. Os dados vêm de /api/saves/painel (core/saves_painel.py), já agrupados por jogo. */
import {api} from "./api.js";
import {actions, button, confirmButton, fmtBytes, heading, hint, row} from "./dom.js";
import {toolStatus} from "./tools.js";
const quando = t => t ? new Date(t * 1000).toLocaleString("pt-BR", {dateStyle: "short", timeStyle: "short"}) : "sem data";
const SITUACAO = {conflict: "Conflito: escolha uma versão", pull: "A nuvem tem versão mais nova", push: "Falta enviar para a nuvem", forget: "Esquecido em outro aparelho", same: "Em dia", local: "Neste PC"};
export function situacao(a) {
  if (a.action === "pull" && !a.local) return "Só na nuvem";
  if (a.action === "push" && !a.heads.length) return "Só neste PC";
  return SITUACAO[a.action] || a.action;
}
const sistema = j => j.code === "?" ? "pasta antiga" : j.code;
const resumoJogo = j => j.arquivos.length === 1 ? situacao(j.arquivos[0]) : SITUACAO[j.situacao];
export async function toolCloudSaves(body) {
  let revision = 0, busy = false, dados = null, aberto = null;
  const perform = async (url, data, feito) => {
    if (busy) return; busy = true; body.querySelectorAll("button:not([data-voltar])").forEach(b => b.disabled = true);  // voltar (B) nunca trava
    try {
      const result = await api(url, data);
      if (result.ok === false || result.errors?.length) throw new Error(result.error || result.errors.map(e => `${e.path}: ${e.error}`).join("; "));
      if (!body.isConnected) return;
      toolStatus(result.conflicts?.length ? `${result.conflicts.length} conflito(s) ainda precisam de escolha.` : feito || "Operação concluída. Versões anteriores preservadas.");
      await carregar();
    } catch (e) { if (body.isConnected) { toolStatus(e.message, true); body.querySelectorAll("button").forEach(b => b.disabled = false); } }
    finally { busy = false; }
  };
  const carregar = async () => {
    const request = ++revision, foco = document.activeElement?.dataset.jogo;
    body.replaceChildren(hint("Comparando saves com a nuvem… pode levar até meio minuto na primeira vez."));
    try {
      const lido = await api("/api/saves/painel");
      if (request !== revision || !body.isConnected) return;
      dados = lido;
      const jogo = aberto && [...dados.jogos, ...dados.outros].find(j => j.chave === aberto);
      if (jogo) await ficha(jogo); else lista(foco);
    } catch (e) { if (request === revision && body.isConnected) { body.replaceChildren(hint(e.message), button("Tentar novamente", carregar)); toolStatus(e.message, true); } }
  };
  const avisos = () => [
    ...(!dados.enabled ? [hint("Configure a nuvem para sincronizar saves. Por enquanto, só o que está neste PC.")] : []),
    ...(dados.erro ? [Object.assign(hint(`${dados.erro} Mostrando só o que está neste PC.`), {className: "hint error"})] : []),
    // Manifesto de outro aparelho ilegível: baixar e esquecer ficam bloqueados (revisão r1 #4).
    ...(dados.unreadable || []).map(u => Object.assign(hint(`Manifesto de saves do ${u.device} ilegível (${u.group}): baixar e esquecer ficam bloqueados até ele ser lido.`), {className: "hint error"}))];
  const lista = foco => {
    aberto = null; revision++;
    const linha = j => {
      const b = button("Abrir", () => ficha(j)); b.dataset.jogo = j.chave; b.setAttribute("aria-label", `Abrir ${j.nome}`);
      return row([j.nome, j.code && sistema(j), resumoJogo(j), j.quando && quando(j.quando)].filter(Boolean).join(" · "), b);
    };
    const parte = (titulo, jogos) => jogos.length ? [heading(`${titulo} (${jogos.length})`), ...jogos.map(linha)] : [];
    const calmo = j => j.situacao === "same" || j.situacao === "local";
    const pendentes = [...dados.jogos, ...dados.outros].filter(j => !calmo(j));
    const nuvem = dados.enabled && !dados.erro;
    body.replaceChildren(
      hint("Feche os emuladores antes de mexer. Os saves valem para todos os aparelhos; os estados ficam em cada um, por isso os do celular não aparecem aqui."),
      ...avisos(),
      actions(...(nuvem ? [button("Sincronizar agora", () => perform("/api/cloud/saves/sync", {}, "Saves sincronizados."))] : []), button("Comparar novamente", carregar)),
      ...parte("Pendentes", pendentes),
      ...(nuvem && !pendentes.length ? [hint("Saves em dia com a nuvem.")] : []),
      ...parte(nuvem ? "Em dia" : "Neste PC", dados.jogos.filter(calmo)),
      ...parte("Outros arquivos dos emuladores", dados.outros.filter(calmo)),
      hint("Jogos de PC, PS4, Xbox e Switch guardam o save na própria loja ou no console: ficam fora do PyRetro."));
    const alvo = foco && [...body.querySelectorAll("[data-jogo]")].find(b => b.dataset.jogo === foco);
    (alvo || body.querySelector("button"))?.focus();
  };
  const ficha = async jogo => {
    aberto = jogo.chave; const request = ++revision;
    const voltar = button("← Todos os saves", () => lista(jogo.chave)); voltar.dataset.voltar = "1";
    // PSP: a pasta é um save só. Versões e fixar ficam nela; nos arquivos sobra o que é de cada um (conflito, esquecer).
    const pastas = [...new Set(jogo.arquivos.map(a => a.pasta).filter(Boolean))];
    const partes = [...jogo.arquivos.filter(a => !a.pasta).map(a => arquivo(a)),
      ...pastas.flatMap(p => { const dela = jogo.arquivos.filter(a => a.pasta === p); return [conjunto(p, dela, jogo.conflitos?.[p]), ...dela.map(a => arquivo(a, !!jogo.conflitos?.[p]))]; })];
    const copias = document.createElement("section");
    body.replaceChildren(actions(voltar), heading([jogo.nome, jogo.code && sistema(jogo)].filter(Boolean).join(" · ")), ...avisos(), ...partes, copias); voltar.focus();
    if (jogo.label && jogo.code !== "?") await guardadas(jogo, copias, () => request === revision && body.isConnected);
  };
  const conjunto = (pasta, arquivos, lados) => {
    const alvo = {pasta, group: arquivos[0].group}, aqui = arquivos.filter(a => a.local);
    const box = document.createElement("section"); box.className = "panel save-file"; box.dataset.pasta = pasta;
    box.append(heading(`Pasta ${pasta.split("/").pop()}`), hint(`Um save só, com ${arquivos.length} arquivo(s): volta e é fixado inteiro.`));
    const escolhas = [];
    if (lados) {
      const escolher = (choice, versoes) => perform("/api/cloud/saves/resolve", {...alvo, choice, ...(versoes ? {versoes} : {})}, "Conflito resolvido na pasta inteira. A outra versão ficou no histórico.");
      box.append(hint("Conflito: escolha de quem fica a pasta inteira. Até lá, nenhum arquivo dela sincroniza."));
      if (aqui.length) escolhas.push(confirmButton(`Manter a pasta deste PC · ${quando(Math.max(...aqui.map(a => a.local.mtime)))}`, "Confirmar: manter a deste PC", () => escolher("local")));
      for (const l of lados) escolhas.push(confirmButton(`Usar a pasta da nuvem: ${l.aparelhos.join(", ")} · ${quando(l.at)}`, "Confirmar: usar esta pasta", () => escolher("remote", l.versoes)));
    }
    const versoes = document.createElement("div");
    const ver = button("Versões anteriores da pasta", () => historico(alvo, versoes)); ver.dataset.versoes = pasta;
    box.append(actions(...escolhas, ver, ...(aqui.length ? [button(`Fixar a pasta atual (${fmtBytes(aqui.reduce((n, a) => n + a.local.size, 0))})`, () => fixar(alvo, versoes, {}))] : [])), versoes);
    return box;
  };
  const arquivo = (a, presa) => {
    const box = document.createElement("section"); box.className = "panel save-file"; box.dataset.path = a.path;
    box.append(heading(a.path.split("/").pop()), hint(`${presa && a.action !== "same" ? "Espera a escolha da pasta" : situacao(a)} · ${a.path}`));
    box.append(hint(a.local ? `Neste PC: gravado em ${quando(a.local.mtime)} · ${fmtBytes(a.local.size)}` : "Neste PC: não há este arquivo"));
    for (const e of a.envios) box.append(hint(`${e.aparelho}: ${e.apagado ? "esqueceu" : "enviou"} em ${quando(e.at)}${e.atual ? " · versão atual da nuvem" : ""}`));
    const acoes = [];
    if (a.action === "conflict" && !a.pasta) {
      const choose = (choice, sha) => perform("/api/cloud/saves/resolve", {path: a.path, group: a.group, choice, ...(sha ? {sha} : {})}, "Conflito resolvido. A outra versão ficou no histórico.");
      if (a.local) acoes.push(confirmButton("Manter deste PC", "Confirmar: manter deste PC", () => choose("local")));
      for (const v of a.nuvem) acoes.push(confirmButton(`${v.apagada ? "Usar exclusão confirmada" : "Usar da nuvem"}: ${v.aparelhos.join(", ")} · ${quando(v.at)}`, "Confirmar: usar esta versão", () => choose("remote", v.sha)));
    }
    const versoes = document.createElement("div");
    if (!a.pasta) { const ver = button("Versões anteriores", () => historico(a, versoes)); ver.dataset.versoes = a.path; acoes.push(ver); }
    if (a.local && !a.pasta) acoes.push(button("Fixar o save atual", () => fixar(a, versoes, {})));
    if (dados.enabled && !dados.erro && a.action !== "forget") acoes.push(confirmButton("Esquecer este save…", `Esquecer este save: ${a.path}`, () => perform("/api/cloud/saves/forget", {path: a.path, group: a.group, expectedLocal: a.local?.sha ?? null, expectedHeads: a.heads, confirm: `Esquecer este save: ${a.path}`}, "Save esquecido em todos os aparelhos na próxima sincronização. A cópia ficou no histórico.")));
    box.append(actions(...acoes), versoes); return box;
  };
  // Um arquivo ({path}) ou uma pasta inteira ({pasta}).
  const alvoDe = a => a.path ? {path: a.path, group: a.group} : {pasta: a.pasta, group: a.group};
  const fixar = async (a, box, extra) => {
    if (busy) return; busy = true;
    try {
      await api("/api/saves/fixar", {...alvoDe(a), ...extra});
      toolStatus(extra.fixada === false ? "Versão solta: volta a contar nas 10 do histórico." : "Versão fixada: a limpeza do histórico não a apaga.");
      await historico(a, box, extra.id);
    } catch (e) { toolStatus(e.message, true); } finally { busy = false; }
  };
  const historico = async (a, box, foco) => {
    try {
      const {versoes} = await api(`/api/saves/versoes?${new URLSearchParams(alvoDe(a))}`);
      if (!box.isConnected) return;
      box.replaceChildren(hint(versoes.length ? "Guardadas neste PC: as 10 mais recentes de cada arquivo e todas as fixadas." : "Nenhuma versão anterior guardada neste PC."), ...versoes.map(v => {
        const b = button(v.fixada ? "Soltar" : "Fixar", () => fixar(a, box, {id: v.id, fixada: !v.fixada})); b.dataset.versao = v.id;
        const incertos = (v.arquivos || []).filter(x => x.incerto).map(x => x.path.split("/").pop());
        const daPasta = v.arquivos ? ` · ${v.arquivos.length} arquivo(s) · em uso até ${quando(v.saiu)}${incertos.length ? ` · sem cópia dessa data, vai a mais próxima: ${incertos.join(", ")}` : ""}` : "";
        const r = row(`${v.fixada ? "★ Fixada · " : ""}gravado em ${quando(v.gravado)} · ${fmtBytes(v.size)}${daPasta}`,
          confirmButton("Restaurar", "Confirmar: restaurar", () => perform("/api/saves/restaurar", {...alvoDe(a), id: v.id}, "Versão restaurada neste PC. O save que estava em uso foi para o histórico. Sincronize para levar aos outros aparelhos.")), b);
        return r;
      }));
      if (foco) box.querySelector(`[data-versao="${CSS.escape(foco)}"]`)?.focus();
    } catch (e) { toolStatus(e.message, true); }
  };
  // Cópias feitas pela ficha do jogo (Backups/Saves do modo TV): são do jogo inteiro e nunca são apagadas pela limpeza.
  const guardadas = async (jogo, box, valido) => {
    try {
      const {items} = await api(`/api/tv/saves/backups?${new URLSearchParams({code: jogo.code, label: jogo.label})}`);
      if (!valido() || !items.length) return;
      box.append(heading("Cópias guardadas do jogo"), ...items.map(c => row(`${c.stamp.replace(/^(\d{4})-(\d\d)-(\d\d)_(\d\d)(\d\d).*/, "$3/$2/$1 $4:$5")} · ${c.arquivos.length} arquivo(s)${c.motivo ? " · " + c.motivo : ""}`,
        confirmButton("Restaurar", "Confirmar: restaurar", () => perform("/api/tv/saves/restore", {code: jogo.code, label: jogo.label, stamp: c.stamp}, "Cópia restaurada. O que estava antes também foi guardado.")))));
    } catch (e) { if (valido()) box.append(hint(e.message)); }
  };
  await carregar();
}
