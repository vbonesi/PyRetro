/* Barra lateral com os cinco destinos (Sistemas, Buscar, Sortear, Adicionar e Mais; plano de 07/12/2026). Fica como
   trilho de ícones e abre com rótulos quando recebe o foco (View/Select, M, ← na borda esquerda, ou o mouse). */
import {load} from "./catalog.js";
import {$, button} from "./dom.js";
import {focusable, rememberFocus} from "./focus.js";
import {closeAllPages} from "./pages.js";
import {openToolById} from "./tools.js";
import {state} from "./state.js";
// Ícones SVG de traço único (currentColor, 24×24, mesmo peso): no lugar de emoji coloridos misturados com glifos de texto.
const ICONS = {
  systems: "M5 7h14a3 3 0 0 1 3 3v4a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3v-4a3 3 0 0 1 3-3zM7 10.5v3M5.5 12h3M16 11.5h.01M17.5 13.5h.01",
  library: "M11 4a7 7 0 1 1 0 14 7 7 0 0 1 0-14zM20 20l-3.5-3.5",
  draw: "M7.5 3.5h9a4 4 0 0 1 4 4v9a4 4 0 0 1-4 4h-9a4 4 0 0 1-4-4v-9a4 4 0 0 1 4-4zM8.5 8.5h.01M15.5 15.5h.01M12 12h.01",
  add: "M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18zM12 8v8M8 12h8",
  tools: "M4 7h16M4 12h16M4 17h10",
  home: "M3 11.5 12 4l9 7.5M5.5 10v10h13V10M10 20v-5.5h4V20",
  wishlist: "M12 20.5s-8-4.9-8-10.7A4.4 4.4 0 0 1 12 7a4.4 4.4 0 0 1 8 2.8c0 5.8-8 10.7-8 10.7z",
  apps: "M3 7h18v11H3zM8 3.5 12 7l4-3.5M8.5 21h7",
  game: "M7 8h10a4 4 0 0 1 4 4v1.5a2.5 2.5 0 0 1-4.3 1.7L15.5 14h-7l-1.2 1.2A2.5 2.5 0 0 1 3 13.5V12a4 4 0 0 1 4-4zM8 10v3M6.5 11.5h3M16 11h.01M18 12.5h.01",
};
function icon(kind) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("class", "dest-icon");
  for (const [k, v] of Object.entries({fill: "none", stroke: "currentColor", "stroke-width": "1.8", "stroke-linecap": "round", "stroke-linejoin": "round"})) svg.setAttribute(k, v);
  path.setAttribute("d", ICONS[kind]); svg.append(path); return svg;
}
export const DESTINATIONS = [["systems", "", "Sistemas"], ["library", "", "Buscar"], ["draw", "", "Sortear"], ["add", "", "Adicionar"], ["tools", "", "Mais"]];
// Cada tela pertence a um destino: a grade de um sistema e as listas (Desejados, Destaques) ficam sob Sistemas; Apps e
// Estatísticas sob Mais; a Biblioteca com filtros é o Buscar.
const OWNER = {systems: "systems", system: "systems", wishlist: "systems", home: "systems", draw: "draw", add: "add", tools: "tools", apps: "tools", stats: "tools"};
export const destinationOf = kind => OWNER[kind] || "library";
export function renderSidebar() {
  const nav = $("destinations");
  if (!nav.querySelector("[data-destination]")) nav.prepend(...DESTINATIONS.map(([kind, , label], i) => {
    const b = button("", () => go(kind)); b.dataset.destination = kind; b.setAttribute("aria-label", `${label} (${i + 1})`);
    b.append(icon(kind), Object.assign(document.createElement("span"), {className: "dest-label", textContent: label}));
    return b;
  }));
  markCurrent(destinationOf(state.kind));
}
// Destino marcado na barra: o da tela atual, ou Adicionar enquanto a página dele está aberta.
export function markCurrent(current) {
  const nav = $("destinations");
  for (const b of nav.children) { if (b.dataset.destination === current) { b.setAttribute("aria-current", "page"); rememberFocus(b); } else b.removeAttribute("aria-current"); }
}
// Atalho fixo para o jogo aberto (emulador em segundo plano): sempre alcançável pelo controle, em qualquer tela.
export function setGameIndicator(name, open) {
  let b = $("game-indicator");
  if (!name) { b?.remove(); return; }
  if (!b) {
    b = button("", () => open()); b.id = "game-indicator";
    b.append(icon("game"), Object.assign(document.createElement("span"), {className: "dest-label"}));
  }
  b.querySelector(".dest-label").textContent = `Em jogo: ${name}`; b.setAttribute("aria-label", `Jogo aberto: ${name}. Voltar ou encerrar`);
  if (!b.isConnected) $("destinations").append(b);
}
export const inSidebar = () => $("sidebar").contains(document.activeElement);
export function focusSidebar() { ($("destinations").querySelector('[aria-current="page"]') || $("destinations").querySelector("button"))?.focus(); }
// De volta ao conteúdo: destaque do Início, primeira capa ou, na Biblioteca, a primeira visão.
export function focusContent() {
  const first = [$("details").hidden ? null : $("close"), $("tool-dialog").hidden ? null : $("tool-close"), $("systems").querySelector("button"), $("spotlight-open"), $("home").querySelector("button"), $("gallery").querySelector("button"), $("quick").querySelector("button"), $("tools").querySelector("button")]
    .find(e => e && !e.hidden && e.getClientRects().length);
  first?.focus();
}
// Com LT/RT os cinco destinos giram: qualquer um fica a no máximo dois passos do Início.
export function stepDestination(delta) {
  // O destino marcado na barra vale mais que a tela de baixo: "Adicionar" é uma página aberta sobre ela.
  const atual = $("destinations").querySelector('[aria-current="page"]')?.dataset.destination || destinationOf(state.kind);
  const index = Math.max(0, DESTINATIONS.findIndex(d => d[0] === atual));
  go(DESTINATIONS[(index + delta + DESTINATIONS.length) % DESTINATIONS.length][0]);
}
export function goDestination(number) { const d = DESTINATIONS[number - 1]; if (d) go(d[0]); }
// Trocar de destino pelo LT/RT ou Alt+N destrói o botão focado: sem isso o foco cai no <body> e a próxima seta vai à barra.
async function go(kind) {
  // Adicionar é a página do fluxo IGDB (#/ferramentas/adicionar), aberta sobre a tela atual.
  if (kind === "add") { closeAllPages(); openToolById("adicionar"); markCurrent("add"); return; }
  const fromBar = inSidebar(); closeAllPages(); await load(kind);
  // A Biblioteca com milhares de jogos demora a desenhar: tenta de novo até o conteúdo existir (ou o usuário focar algo).
  for (let i = 0; i < 80 && !fromBar && !focusable().includes(document.activeElement); i++) {
    focusContent(); if (focusable().includes(document.activeElement)) break;
    await new Promise(resolve => setTimeout(resolve, 150));
  }
}
