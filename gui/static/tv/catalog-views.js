/* Telas que não são a grade comum: pódio do Ranking, Sortear, Apps e Estatísticas. */
import {api} from "./api.js";
import {gameCard} from "./cards.js";
import {$, button, formatHours, report} from "./dom.js";
import {RODA, state} from "./state.js";
import {ATALHOS, guardar} from "./filtro.js";
import {openChoicePanel} from "./panel.js";
import {symbolBox} from "./icons.js";
import {load, semFiltro, drawFromList} from "./catalog.js";
// Top 3 da seleção atual (depois de filtro e busca); 2-1-3 em tela larga, 1-2-3 em retrato (CSS).
export function podium(ranked) {
  const section = document.createElement("section"); section.className = "podium"; section.setAttribute("aria-label", "Top 3 desta seleção");
  const title = document.createElement("h3"); title.textContent = "Top 3 desta seleção";
  const row = document.createElement("div"); row.className = "podium-row";
  ranked.slice(0, 3).forEach((g, i) => { const card = gameCard(g); card.classList.add("podium-place", `place-${i + 1}`); card.dataset.place = String(i + 1); row.append(card); });
  section.append(title, row);
  const last = ranked[2]?.tracking.nota, tied = ranked.filter(g => g.tracking.nota === last).length;
  if (ranked.length > 3 && tied > 1 && ranked[3].tracking.nota === last) {
    const note = document.createElement("p"); note.className = "podium-note";
    note.textContent = `Empate na nota ${String(last).replace(".", ",")}: a ordem entre empatados é alfabética, não de preferência.`;
    section.append(note);
  }
  return section;
}
// Página Sortear: grade de atalhos que só preenchem o filtro de uma tela e sorteiam dela.
export function renderDraw() {
  const gallery = $("gallery"); gallery.replaceChildren();
  for (const a of ATALHOS) {
    const card = button("", () => runShortcut(a)); card.className = "game system-card stat-card"; card.dataset.atalho = a.id;
    const icon = symbolBox(a.icone);
    const name = document.createElement("strong"); name.textContent = a.rotulo;
    const hint = document.createElement("small"); hint.textContent = a.tela === "wishlist" ? "Desejados" : "Biblioteca";
    card.append(icon, name, hint); gallery.append(card);
  }
  report("Escolha um atalho: ele ajusta o filtro e sorteia da lista. Em qualquer lista, Sortear desta lista usa o filtro ativo.");
}
async function runShortcut(a) {
  let onde = a.filtro.onde;
  if (a.escolherPlataforma) {
    onde = await new Promise(resolve => openChoicePanel("Plataforma do desejo", [{items: [["", "Qualquer plataforma"], ...RODA.map(([id, l]) => [id, l])]}], "", v => resolve(v ? [v] : []), $("gallery").querySelector(`[data-atalho="${a.id}"]`)));
  }
  guardar(a.tela, {...a.filtro, onde});
  await load(a.tela);
  await drawFromList();
}
export function renderApps() {
  $("gallery").replaceChildren(...state.items.map(g => {
    const card = button(g.name, () => launchApp(g)); card.className = "game system-card"; return card;
  }));
  report("Escolha um aplicativo para abrir.");
}
// Estatísticas: os números da web em cartões; cada um leva à coleção que explica o número.
export function renderStats() {
  const s = state.stats, gallery = $("gallery"); gallery.replaceChildren();
  if (!s) return;
  const tile = (symbol, value, label, go) => {
    const card = button("", go); card.className = "game system-card stat-card";
    const big = /^[a-z]+$/.test(String(symbol)) ? symbolBox(symbol) : Object.assign(document.createElement("span"), {className: "system-symbol", textContent: symbol});
    const name = document.createElement("strong"); name.textContent = value;
    const hint = document.createElement("small"); hint.textContent = label;
    card.append(big, name, hint); return card;
  };
  const abrir = (kind, view) => load(kind, "", {...semFiltro(), ...view});
  const byLibrary = (field, value) => async () => { await abrir("library", {[field]: value}); $("gallery").querySelector("button")?.focus(); };
  gallery.append(
    tile("pad", s.total.toLocaleString("pt-BR"), "jogos na Biblioteca", () => abrir("library")),
    tile("play", s.jogando, "jogando agora", () => abrir("playing")),
    tile("check", s.zerados, "finalizados", () => abrir("library", {quick: "finished"})),
    tile("trophy", s.platinados, "platinados", () => abrir("library", {quick: "finished"})),
    tile("star", s.nota_media == null ? "—" : s.nota_media.toFixed(2).replace(".", ","), `nota média · ${s.com_nota} com nota`, () => abrir("ranking")),
    tile("clock", formatHours(s.tempo_total_horas), "de jogo registrado", () => abrir("library", {order: "time"})),
    tile("heart", s.desejados, "nos Desejados", () => abrir("wishlist")));
  const top = (field, title, filter) => {
    const counts = new Map(); for (const g of s.library) if (g[field]) counts.set(g[field], (counts.get(g[field]) || 0) + 1);
    const heading = document.createElement("h3"); heading.className = "stats-heading"; heading.textContent = title; gallery.append(heading);
    for (const [name, n] of [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "pt-BR")).slice(0, 8))
      gallery.append(tile(n, name, `${n} jogos`, byLibrary(filter, name)));
  };
  top("plataforma", "Por plataforma", "filter"); top("genero", "Por gênero", "genre");
  report(`${s.total} jogos · ${s.com_genero} com gênero · escolha um cartão para ver a lista`);
}
export async function launchApp(app, target = "play-status") {
  if (state.busy) return; state.busy = true;
  try {
    const result = await api("/api/tv/apps/launch", {id: app.id});
    const message = result.already_running ? `${app.name} já está aberto. Volte à janela existente para continuar.` : `${app.name}: abertura solicitada.`;
    report(message, false, "play-status");
    if (target !== "play-status") report(message, false, target);
  }
  catch (e) { report(e.message, true, "play-status"); if (target !== "play-status") report(e.message, true, target); }
  finally { state.busy = false; }
}
