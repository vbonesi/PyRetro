/* Entrar no acervo: adicionar jogo pelo IGDB e marcar os ports do RecompLauncher. */
import {api} from "./api.js";
import {$, actions, button, choice, confirmButton, heading, hint, row} from "./dom.js";
import {openTextEntry} from "./search.js";
import {toolStatus} from "./tools.js";
// Adicionar jogo: nome, plataforma e situação -> busca no IGDB -> escolher -> prévia (capa, gênero, onde roda, duplicata) -> adicionar.
// Contrato das rotas em docs/historico/plano-lista-unica-2026-11-27.md (/api/adicionar/{buscar,preparar,aplicar}).
export const ADD_PLATAFORMAS = [["switch", "Switch"], ["ps4", "PS4"], ["xbox", "Xbox Series S"], ["pc", "PC"], ["switch2", "Switch 2"], ["retro", "Retrô"]];  // prioridade do Victor: Switch, depois PS4
export const ADD_RETRO = ["FC", "SFC", "MD", "SMS", "GG", "GB", "GBC", "GBA", "N64", "PCE", "PCECD"].map(c => [c, c]);
export const ADD_SITUACOES = [["quero", "Quero jogar"], ["tenho", "Tenho"], ["joguei", "Joguei"]];
export async function toolAdicionar(body) {
  const f = {nome: "", plataforma: "switch", loja: "Steam", retro: "GBA", situacao: "quero"};
  const chave = () => f.plataforma === "retro" ? f.retro : f.plataforma;
  const dados = extra => ({nome: f.nome, plataforma: chave(), loja: f.plataforma === "pc" ? f.loja : undefined, situacao: f.situacao, ...extra});
  const drawForm = () => {
    if (f.plataforma === "retro" && f.situacao === "quero") f.situacao = "tenho";
    body.replaceChildren(hint("Digite o nome, escolha a plataforma e a situação. O PyRetro busca o jogo no IGDB e preenche capa, gênero, desenvolvedora, lançamento e sinopse."),
      actions(button(`Nome: ${f.nome || "—"}`, () => openTextEntry("Nome do jogo", f.nome, v => { f.nome = v; drawForm(); }))),
      heading("Plataforma"), choice(ADD_PLATAFORMAS, f.plataforma, v => { f.plataforma = v; drawForm(); }),
      ...(f.plataforma === "pc" ? [heading("Loja"), choice([["Steam", "Steam"], ["Epic", "Epic"], ["GOG", "GOG"], ["Amazon", "Amazon"]], f.loja, v => f.loja = v)] : []),
      ...(f.plataforma === "retro" ? [heading("Sistema"), choice(ADD_RETRO, f.retro, v => f.retro = v)] : []),
      heading("Situação"), choice(ADD_SITUACOES.filter(([v]) => f.plataforma !== "retro" || v !== "quero"), f.situacao, v => f.situacao = v),
      actions(button("Buscar", buscar)));
  };
  const buscar = async () => {
    if (f.nome.trim().length < 2) return toolStatus("Digite o nome do jogo.", true);
    toolStatus("Buscando no IGDB…");
    try {
      const r = await api("/api/adicionar/buscar", dados());
      toolStatus(r.candidatos.length ? "" : "Nenhum jogo achado. Tente outro nome.", !r.candidatos.length);
      body.replaceChildren(heading("Qual deles?"), ...r.candidatos.map(c => row(`${c.nome}${c.ano ? ` (${c.ano})` : ""} · ${c.plataformas.join(", ") || "—"}`, button("Escolher", () => preparar(c)))),
        actions(button("← Mudar a busca", drawForm)));
      body.querySelector("button")?.focus();
    } catch (e) { toolStatus(e.message, true); }
  };
  const preparar = async c => {
    toolStatus("Conferindo duplicata e preenchendo…");
    try {
      const p = await api("/api/adicionar/preparar", dados({nome: c.nome, igdb_id: c.igdb_id}));
      toolStatus("");
      const campos = p.campos, onde = Object.entries(p.onde?.plataformas || {}).filter(([, e]) => e.existe).map(([k]) => k).join(", ") || "—";
      const aplicar = async (modo, alvo_id) => {
        try {
          const r = await api("/api/adicionar/aplicar", dados({nome: c.nome, igdb_id: c.igdb_id, modo, alvo_id}));
          toolStatus(`${r.nome}: ${modo === "atualizar" ? "atualizado" : "adicionado"}${r.unidos?.length ? ` e unido a ${r.unidos.length} card(s)` : ""}.${r.faltando?.length ? ` Faltou: ${r.faltando.join(", ")}.` : ""}`);
          f.nome = ""; drawForm();
        } catch (e) { toolStatus(e.message, true); }
      };
      const dup = p.duplicata || {}, rel = dup.relacionados || [];
      body.replaceChildren(heading(p.nome), hint(`${p.plataforma} · ${ADD_SITUACOES.find(([v]) => v === p.situacao)?.[1]}`),
        hint(`Gênero: ${campos.genero || "—"} · Desenvolvedora: ${campos.desenvolvedora || "—"} · Lançamento: ${campos.lancamento || "—"}`),
        hint(`Capa: ${p.capa_url ? "IGDB" : "SteamGridDB, se achar"} · Roda em: ${onde}`),
        hint(`Sinopse: ${campos.sinopse ? (campos.sinopse_lingua === "en" ? "resumo do IGDB em inglês (a IA traduz depois)" : "da Steam, em português") : "sem texto"}`),
        ...(p.faltando?.length ? [hint(`Vai ficar marcado como faltando: ${p.faltando.join(", ")}.`)] : []),
        ...(dup.mesmo ? [hint(`Já existe: ${dup.mesmo.nome} (${dup.mesmo.plataforma}).`), actions(confirmButton("Atualizar o card existente", "Confirmar: atualizar", () => aplicar("atualizar", dup.mesmo.id)))]
          : [actions(confirmButton("Criar o card", "Confirmar: criar", () => aplicar("criar")))]),
        ...(!dup.mesmo && rel.length ? [hint(`Versões que já têm card: ${rel.map(r => `${r.nome} (${r.relacao})`).join(", ")}.`),
          actions(confirmButton("Criar e unir às versões", "Confirmar: criar e unir", () => aplicar("unir")))] : []),
        actions(button("← Voltar", drawForm)));
      body.querySelector(".actions button")?.focus();
    } catch (e) { toolStatus(e.message, true); }
  };
  drawForm();
}
// Ports do RecompLauncher (RL2, 08/12/2026): o PyRetro só lê o catálogo do RecompLauncher. Confirmar liga a marca
// "port" do cartão e guarda qual port é (vai ao celular); o jogo continua no console e a ROM continua necessária.
export function recompDesc(p) {
  return `${p.nome} · ${p.linux ? "Linux" : "Windows (Proton)"}${p.android ? " · tem versão para o celular" : ""}${p.instalado ? " · instalado" : ""}`;
}
export async function toolRecomp(body) {
  body.replaceChildren(hint("Lendo o catálogo do RecompLauncher…"));
  const r = await api("/api/recomp/revisao");
  if (!r.disponivel) return body.replaceChildren(hint("RecompLauncher não encontrado neste PC (ou ainda sem catálogo baixado). Abra o app uma vez para ele baixar a lista de ports."));
  // Três abas (eram ~250 botões numa lista só): o que falta marcar, o que já está marcado e o que só casa pelo nome.
  const abas = [
    ["marcar", "A marcar", () => r.certos.filter(x => !x.marcado), "Casados pelo IGDB que ainda não têm a marca."],
    ["marcados", "Marcados", () => [...r.certos, ...r.duvidas].filter(x => x.marcado), "Já têm a marca \"Tem port\"; o botão desmarca."],
    ["duvidas", "Dúvidas", () => r.duvidas.filter(x => !x.marcado), "Só o nome bate: confira se é o mesmo jogo antes de marcar."]];
  let aba = "marcar";
  const tabs = document.createElement("div"); tabs.className = "filterbar recomp-abas";
  const lista = document.createElement("div"); lista.className = "recomp-lista";
  const contar = () => { for (const [i, [, label, itens]] of abas.entries()) tabs.children[i].textContent = `${label} (${itens().length})`; };
  const send = async (linhas, ligar) => {
    const d = await api("/api/recomp/marcar", {cartoes: linhas.map(x => x.cartao), ligar});
    for (const x of linhas) { x.marcado = ligar; x.draw?.(); }
    contar();
    toolStatus(d.mudou ? `${ligar ? "Marcados" : "Desmarcados"}: ${d.mudou}.` : "Nada mudou.");
  };
  const linha = x => {
    const b = button("", async () => { try { await send([x], !x.marcado); } catch (e) { toolStatus(e.message, true); } b.focus(); });
    x.draw = () => { b.textContent = x.marcado ? "Tem port" : x.manual ? "Guardar este port" : "Marcar port"; if (x.marcado) x.manual = false; b.setAttribute("aria-pressed", String(x.marcado)); };
    x.draw(); return row(`${x.nome} (${x.plataforma}) → ${recompDesc(x.port)}${x.manual ? " · já marcado à mão" : ""}`, b);
  };
  // A linha marcada continua na aba (para desfazer); trocar de aba redistribui.
  const abrir = id => {
    aba = id; const [, , itens, dica] = abas.find(a => a[0] === id), linhas = itens();
    for (const [i, b] of [...tabs.children].entries()) b.setAttribute("aria-pressed", String(abas[i][0] === aba));
    const todos = id === "marcar" && linhas.length ? [actions(confirmButton(`Marcar os ${linhas.length} desta aba`, "Confirmar: marcar todos", async () => {
      try { await send(linhas.filter(x => !x.marcado), true); } catch (e) { toolStatus(e.message, true); } }))] : [];
    lista.replaceChildren(hint(dica), ...todos, ...linhas.map(linha), ...(linhas.length ? [] : [hint("Nada nesta aba.")]));
  };
  for (const [id] of abas) { const b = button("", () => abrir(id)); b.dataset.aba = id; tabs.append(b); }
  body.replaceChildren(hint("Port de fã não substitui a ROM: o port precisa dela, e o jogo continua no console. Confirmar liga a marca \"Tem port\" e guarda qual port é."), tabs, lista);
  contar(); abrir(aba);
}
