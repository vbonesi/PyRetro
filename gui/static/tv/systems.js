/* Tela Sistemas (R2 do plano de 07/12/2026): três carrosséis de cartões (Modernos, Retrô, Listas), um cartão por console.
   Cada carrossel é uma fileira (.shelf): ←→ correm o carrossel e ↑↓ trocam de carrossel pelo mesmo motor de foco do
   Início (focus.js), com memória por fileira. Os cartões vêm de /api/tv/systems (core/sistemas.py). */
import {gameCard} from "./cards.js";
import {$, button, report} from "./dom.js";
import {cardGames} from "./state.js";
// Silhuetas de reserva (desenho próprio, sem marca): ficam no lugar do logo oficial quando ele não está no cache (R6).
export const SILHUETAS = {
  handheld: '<rect x="2" y="4" width="60" height="32" rx="6"/><rect x="20" y="9" width="24" height="22" rx="2"/><path d="M10 20h6M13 17v6"/><circle cx="51" cy="17" r="2" fill="currentColor"/><circle cx="51" cy="24" r="2" fill="currentColor"/>',
  hybrid: '<rect x="14" y="4" width="36" height="32" rx="3"/><rect x="2" y="4" width="12" height="32" rx="6"/><rect x="50" y="4" width="12" height="32" rx="6"/><circle cx="8" cy="14" r="2" fill="currentColor"/><circle cx="56" cy="26" r="2" fill="currentColor"/>',
  pad: '<path d="M14 6h36c7 0 11 10 12 22 1 9-7 10-11 4l-5-6H18l-5 6c-4 6-12 5-11-4C3 16 7 6 14 6z"/><path d="M17 16v8M13 20h8"/><circle cx="45" cy="17" r="2" fill="currentColor"/><circle cx="49" cy="22" r="2" fill="currentColor"/>',
  box: '<rect x="4" y="10" width="56" height="22" rx="4"/><path d="M10 26h14M44 18h10"/><circle cx="40" cy="25" r="3"/>',
  pc: '<rect x="10" y="3" width="44" height="26" rx="3"/><path d="M4 36h56M24 29v7M40 29v7"/>',
  cart: '<path d="M12 4h40v30H12z"/><path d="M18 4v8h28V4M18 34v-6h28v6"/>',
  disc: '<circle cx="32" cy="20" r="17"/><circle cx="32" cy="20" r="5"/>',
  arcade: '<path d="M18 2h28v36H18z"/><rect x="23" y="7" width="18" height="12"/><path d="M26 26v6M24 26h4"/><circle cx="38" cy="28" r="2" fill="currentColor"/>',
  star: '<path d="M32 3l5 11 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1z"/>',
  wrench: '<path d="M20 34l18-18M38 16a8 8 0 1 0 8-8l-5 5-4-1-1-4 5-5"/>',
  play: '<circle cx="32" cy="20" r="17"/><path d="M27 12l12 8-12 8z" fill="currentColor"/>',
};
export function silhueta(kind) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 64 40"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("class", "sys-mark");
  for (const [k, v] of Object.entries({fill: "none", stroke: "currentColor", "stroke-width": "3", "stroke-linejoin": "round"})) svg.setAttribute(k, v);
  svg.innerHTML = SILHUETAS[kind] || SILHUETAS.pad; return svg;
}
// Logo oficial (R6): /api/tv/logos/<chave>.svg vem do cache do Drive; sem ele (404), fica a silhueta.
function marca(c) {
  const box = document.createElement("span"); box.className = "sys-logo"; box.append(silhueta(c.silhueta));
  if (c.temLogo) {
    const img = new Image(); img.alt = ""; img.className = "sys-mark"; img.src = `/api/tv/logos/${encodeURIComponent(c.logo)}.svg`;
    img.onload = () => box.replaceChildren(img);
  }
  return box;
}
// Selo de Mais › Saúde do acervo (core/saude.py:selos). O símbolo repete a cor, para não depender só dela.
const SELOS = {ok: "✓", atencao: "!", problema: "✗"};
function selo(saude) {
  const s = Object.assign(document.createElement("span"), {className: `sys-saude ${saude.estado}`, textContent: SELOS[saude.estado], title: saude.texto});
  s.setAttribute("aria-hidden", "true"); return s;
}
export function systemCard(c, open) {
  const b = button("", () => open(c)); b.className = "game sys-card"; b.dataset.key = `sistema:${c.code}`; b.dataset.system = c.code;
  b.style.setProperty("--c", c.cor);
  const nome = Object.assign(document.createElement("strong"), {textContent: c.nome});
  const n = Object.assign(document.createElement("small"), {textContent: `${c.contagem.toLocaleString("pt-BR")} ${c.contagem === 1 ? "jogo" : "jogos"}`});
  b.append(marca(c), nome, n); b.setAttribute("aria-label", `${c.nome}: ${n.textContent}${SELOS[c.saude?.estado] ? `. ${c.saude.texto}` : ""}`);
  if (SELOS[c.saude?.estado]) b.append(selo(c.saude));
  return b;
}
// "Continuar": o que está em andamento (o mais recente primeiro, ordem do servidor) a um A de distância, antes dos consoles.
const CONTINUAR = 8;
// "Neste PC": o que abre agora (instalado ou ROM baixada), os abertos por último primeiro (23/12/2026).
const NESTE_PC = 16;
const FILEIRAS = {
  continuar: {titulo: "Continuar", max: CONTINUAR, chave: "pyretro-continuar", verTudo: "Ver tudo: jogando"},
  "neste-pc": {titulo: "Neste PC", max: NESTE_PC, chave: "pyretro-neste-pc", verTudo: "Ver tudo: neste PC"},
};
function fileira(id, games, verTudo) {
  const def = FILEIRAS[id];
  const section = document.createElement("section"); section.className = "home-section sys-section cont-section"; section.dataset.shelf = id;
  const heading = Object.assign(document.createElement("h3"), {textContent: def.titulo});
  const row = document.createElement("div"); row.className = "shelf sys-row cont-row"; row.dataset.region = `carrossel-${id}`; row.setAttribute("aria-label", def.titulo);
  row.append(...games.slice(0, def.max).map(gameCard));
  const all = button("Ver tudo →", verTudo); all.className = "see-all"; all.setAttribute("aria-label", def.verTudo); row.append(all);
  section.append(heading, row); return section;
}
// Guardado neste aparelho: na abertura a fileira já nasce pronta (um A para continuar) e é conferida em seguida.
// Só o que desenha o cartão (chave, nome, capa, plataforma); o resto vem do servidor, e a ficha abre pela chave
// (`guardado` marca o esboço), senão nota e situação velhas apareceriam na ficha antes da conferência.
// Guardadas neste aparelho: na abertura as fileiras já nascem prontas (um A para jogar) e são conferidas em seguida.
// Só o que desenha o cartão (chave, nome, capa, plataforma); o resto vem do servidor, e a ficha abre pela chave
// (`guardado` marca o esboço), senão nota e situação velhas apareceriam na ficha antes da conferência.
const esboco = g => ({key: g.key, name: g.name, cover: g.cover, platform: g.platform, code: g.code, favorite: !!g.favorite, guardado: true});
function guardados(id) {
  const {chave, max} = FILEIRAS[id];
  try {
    const lista = JSON.parse(localStorage.getItem(chave) || "[]");
    return Array.isArray(lista) ? lista.filter(g => g && typeof g.key === "string" && typeof g.name === "string").slice(0, max).map(esboco) : [];
  } catch (_) { return []; }
}
export const continuarGuardado = () => guardados("continuar");
export const nestePcGuardado = () => guardados("neste-pc");
function guardar(id, games) { try { localStorage.setItem(FILEIRAS[id].chave, JSON.stringify(games.slice(0, FILEIRAS[id].max).map(esboco))); } catch (_) { /* só nesta sessão */ } }
// Troca só a fileira (sem redesenhar os consoles, que recarregariam os logos). O foco volta ao mesmo jogo; quem ainda
// não saiu do primeiro cartão da tela vai para o primeiro da fileira que entrou no topo.
function atualizar(id, games, verTudo) {
  guardar(id, games);
  const {max} = FILEIRAS[id], box = $("systems"), antiga = box.querySelector(`[data-shelf="${id}"]`);
  const foco = document.activeElement, primeiro = box.querySelector("button");
  const chaves = lista => lista.map(g => g.key).join("\n");
  // Cartões esboçados (vindos do guardado) são sempre trocados pelos inteiros.
  const atuais = antiga ? [...antiga.querySelectorAll(".game")].map(c => cardGames.get(c)) : [];
  if (antiga && !atuais.some(g => g?.guardado) && chaves(atuais) === chaves(games.slice(0, max))) {
    [...antiga.querySelectorAll(".game")].forEach((c, i) => Object.assign(cardGames.get(c), games[i]));
    return;
  }
  const nova = games.length ? fileira(id, games, verTudo) : null;
  if (antiga) nova ? antiga.replaceWith(nova) : antiga.remove();
  else if (nova) {  // "Continuar" no topo; "Neste PC" logo abaixo dele
    const acima = id === "neste-pc" && box.querySelector('[data-shelf="continuar"]');
    if (acima) acima.after(nova); else box.prepend(nova);
  }
  if (antiga?.contains(foco)) ([...(nova?.querySelectorAll(".game") || [])].find(c => c.dataset.key === foco.dataset.key) || box.querySelector("button"))?.focus({preventScroll: true});
  else if (nova && foco === primeiro && box.firstElementChild === nova) nova.querySelector("button").focus({preventScroll: true});
}
export const atualizarContinuar = (games, verTudo) => atualizar("continuar", games, verTudo);
export const atualizarNestePc = (games, verTudo) => atualizar("neste-pc", games, verTudo);
export function renderSystems(data, open, continuar = [], verTudo = () => {}, nestePc = [], verNestePc = () => {}) {
  const box = $("systems"); box.replaceChildren();
  if (!data) return;
  if (continuar.length) box.append(fileira("continuar", continuar, verTudo));
  if (nestePc.length) box.append(fileira("neste-pc", nestePc, verNestePc));
  for (const g of data.grupos) {
    if (!g.cartoes.length) continue;
    const section = document.createElement("section"); section.className = "home-section sys-section"; section.dataset.shelf = `sistemas-${g.id}`;
    const heading = Object.assign(document.createElement("h3"), {textContent: g.nome});
    const row = document.createElement("div"); row.className = "shelf sys-row"; row.dataset.region = `carrossel-${g.id}`; row.setAttribute("aria-label", g.nome);
    for (const c of g.cartoes) row.append(systemCard(c, open));
    section.append(heading, row); box.append(section);
  }
  report(`${data.total.toLocaleString("pt-BR")} jogos · escolha um sistema`);
}
