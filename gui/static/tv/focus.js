import {$} from "./dom.js";
import {state} from "./state.js";
// Prateleiras (fileiras do Início): o card focado fica na 1ª coluna visível e a fileira desliza por baixo, sem barra
// de rolagem. Uma animação por vez: passos repetidos (D-pad segurado) só guardam o destino mais novo.
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const shelfAnim = new WeakMap();
function ensureVisibleY(el) {
  const box = el.getBoundingClientRect(), footer = document.querySelector("footer")?.getBoundingClientRect().height || 0;
  const over = box.bottom - (innerHeight - footer - 8), under = box.top - 8;
  if (over > 0) scrollBy({top: over}); else if (under < 0) scrollBy({top: under});
}
export function alignShelf(card) {
  const row = card.closest(".shelf"); if (!row) return;
  ensureVisibleY(card);
  // Sistemas: carrossel curto, só rola o que o cartão focado precisa para aparecer inteiro.
  if (row.classList.contains("sys-row")) {
    const caixa = row.getBoundingClientRect(), alvo = card.getBoundingClientRect(), folga = parseFloat(getComputedStyle(row).paddingLeft || "0");
    const passo = alvo.left < caixa.left + folga ? alvo.left - caixa.left - folga : alvo.right > caixa.right - folga ? alvo.right - caixa.right + folga : 0;
    if (passo) row.scrollBy({left: passo, behavior: reduced() ? "instant" : "smooth"});
    return;
  }
  const state = shelfAnim.get(row) || {busy: false, target: null, last: null}; shelfAnim.set(row, state);
  state.target = Math.max(0, card.getBoundingClientRect().left - row.getBoundingClientRect().left + row.scrollLeft - parseFloat(getComputedStyle(row).paddingLeft || "0"));
  if (state.busy) return;
  const step = () => {
    const left = state.target; state.target = null; state.busy = true; state.last = left;
    row.scrollTo({left, behavior: reduced() ? "instant" : "smooth"});
    setTimeout(() => { state.busy = false; if (state.target != null && state.target !== state.last) step(); }, reduced() ? 0 : 160);
  };
  step();
}
document.addEventListener("focusin", e => { const card = e.target instanceof HTMLElement && e.target.closest?.(".shelf > button"); if (card) alignShelf(card); });
export function focusable() {
  const root = document.querySelector("dialog[open]") || document;
  // As setas ‹ › das fileiras são só do mouse: controle e teclado correm a fileira pelo próprio foco.
  const mouse = document.body.dataset.input === "mouse";
  return [...root.querySelectorAll("button:not(:disabled),a[href],input")].filter(e => !e.hidden && e.getClientRects().length && (mouse || !e.closest(".shelf-controls, footer")));
}
// Colunas da grade pelo estilo calculado (uma leitura só); fora de uma grade CSS, pelos cartões da 1ª linha.
function colunas(gallery, cards) {
  const estilo = getComputedStyle(gallery);
  if (estilo.display === "grid") return Math.max(1, estilo.gridTemplateColumns.split(" ").length);
  const top = cards[0].getBoundingClientRect().top;
  return Math.max(1, cards.filter(e => Math.abs(e.getBoundingClientRect().top - top) < 5).length);
}
function galleryMove(direction, current) {
  // Na grade: esquerda/direita seguem a ordem dos cards (quebrando de linha); no fim da lista ficam onde estão em vez de subir aos menus.
  const gallery = $("gallery"); if (!gallery || state.kind === "home" || !gallery.contains(current)) return false;
  // O pódio do Ranking (3 capas em ordem visual 2º-1º-3º) fica fora da grade: ali vale a geometria.
  if (current.closest(".podium")) return false;
  // Cartões são filhos diretos da grade (o pódio é uma <section>): sem medir um a um, mesmo com milhares.
  const cards = [...gallery.children].filter(e => e.tagName === "BUTTON" && !e.hidden && !e.disabled);
  const index = cards.indexOf(current); if (index < 0) return false;
  const columns = colunas(gallery, cards);
  if (direction === "left" && index % columns === 0) return false; // borda esquerda: a geometria leva à barra lateral
  let target = direction === "right" ? index + 1 : direction === "left" ? index - 1 : direction === "down" ? index + columns : index - columns;
  if (direction === "up" && target < 0) return false;
  if (target >= cards.length) target = direction === "down" && Math.floor(index / columns) < Math.floor((cards.length - 1) / columns) ? cards.length - 1 : index;
  if (target < 0) target = 0;
  cards[target].focus({preventScroll: true}); cards[target].scrollIntoView({block: "nearest", inline: "nearest"});
  return true;
}
// Vizinho por geometria: dos retângulos candidatos, o que fica na direção pedida com menor custo (distância no
// eixo + 4× o desvio no eixo cruzado). Função pura: recebe e devolve retângulos {x, y, width, height}.
export function pickNeighbor(from, candidates, direction) {
  const x = from.x + from.width / 2, y = from.y + from.height / 2;
  let best = -1, score = Infinity;
  candidates.forEach((b, i) => {
    const dx = b.x + b.width / 2 - x, dy = b.y + b.height / 2 - y;
    const primary = direction === "left" ? -dx : direction === "right" ? dx : direction === "up" ? -dy : dy;
    const cross = Math.abs(direction === "left" || direction === "right" ? dy : dx);
    if (primary <= 2) return;
    const cost = primary + cross * 4;
    if (cost < score) { best = i; score = cost; }
  });
  return best;
}
// Grade irregular (filtro em colunas): ↑/↓ vão à linha seguinte, na coluna mais próxima (a geometria pularia uma
// linha curta de fim de seção); ←/→ ficam na própria linha. Função pura sobre retângulos, como pickNeighbor.
export function pickRow(from, candidates, direction) {
  const centro = r => [r.x + r.width / 2, r.y + r.height / 2], [x, y] = centro(from), meia = from.height / 2;
  const vertical = direction === "up" || direction === "down", sinal = direction === "down" || direction === "right" ? 1 : -1;
  const lista = candidates.map((r, i) => { const [cx, cy] = centro(r); return {i, dx: cx - x, dy: cy - y}; })
    .filter(c => vertical ? c.dy * sinal > meia : Math.abs(c.dy) <= meia && c.dx * sinal > 2);
  if (!lista.length) return -1;
  if (!vertical) return lista.sort((a, b) => a.dx * sinal - b.dx * sinal)[0].i;
  const linha = Math.min(...lista.map(c => c.dy * sinal));
  return lista.filter(c => c.dy * sinal <= linha + meia).sort((a, b) => Math.abs(a.dx) - Math.abs(b.dx))[0].i;
}
// Memória por região: cada área marcada com data-region (menu, filtros, galeria, cada fileira) lembra o último
// botão focado; ao entrar nela por outra direção, o foco volta para ele em vez de cair no mais próximo.
const memory = new Map();
export function regionOf(el) { return el.closest?.("[data-region]")?.dataset.region || el.closest?.("dialog, .page")?.id || "pagina"; }
document.addEventListener("focusin", e => { if (e.target instanceof HTMLElement) memory.set(regionOf(e.target), e.target); });
export function rememberFocus(el) { memory.set(regionOf(el), el); }
export function recallFocus(region, nodes) { const el = memory.get(region); return el && el.isConnected && nodes.includes(el) ? el : null; }
// Entrando numa fileira por cima ou por baixo sem memória: o card da 1ª coluna visível, não o que calha sob o eixo x.
function firstInShelf(el, nodes) {
  const row = el.closest?.(".shelf"); if (!row) return null;
  const left = row.getBoundingClientRect().left;
  const cards = nodes.filter(e => row.contains(e) && e.getBoundingClientRect().left >= left - 2);
  return cards.sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left)[0] || null;
}
export function move(direction) {
  const current = document.activeElement;
  // Dentro da grade (o caso mais repetido, com o direcional segurado) não precisa listar os botões da tela toda.
  if (!document.querySelector("dialog[open]") && galleryMove(direction, current)) return;
  const nodes = focusable();
  const filtro = current.closest?.(".panel-filter");
  if (filtro && nodes.includes(current)) {
    const dentro = nodes.filter(e => e !== current && filtro.contains(e));
    const alvo = dentro[pickRow(current.getBoundingClientRect(), dentro.map(e => e.getBoundingClientRect()), direction)];
    if (alvo) { alvo.focus({preventScroll: true}); alvo.scrollIntoView({block: "nearest"}); }
    return;
  }
  if (!nodes.includes(current)) { (recallFocus(regionOf(current), nodes) || nodes[0])?.focus(); return; }
  // ↑/↓ não atravessam entre a barra lateral e o conteúdo (a barra fica ao lado, não abaixo da ficha).
  const inBar = regionOf(current) === "barra", vertical = direction === "up" || direction === "down";
  const others = nodes.filter(e => e !== current && !(vertical && (regionOf(e) === "barra") !== inBar));
  // ← sem vizinho à esquerda na própria região (destaque, cabeçalho, filtros, galeria, fileiras): vai à barra lateral.
  if (direction === "left" && regionOf(current) !== "barra") {
    const region = regionOf(current), same = others.filter(e => regionOf(e) === region);
    if (pickNeighbor(current.getBoundingClientRect(), same.map(e => e.getBoundingClientRect()), "left") < 0) {
      const bar = recallFocus("barra", nodes) || nodes.find(e => regionOf(e) === "barra");
      if (bar) { bar.focus({preventScroll: true}); return; }
    }
  }
  // Num carrossel, ←/→ andam um cartão na própria fileira. Pela geometria, o cartão anterior (já escondido sob a barra
  // lateral) perdia para um botão da barra ou da fileira de baixo; no último cartão, → fica onde está.
  const row = (direction === "left" || direction === "right") && current.closest?.(".shelf");
  if (row) {
    const cards = nodes.filter(e => e.parentElement === row), i = cards.indexOf(current);
    const alvo = i < 0 ? null : cards[i + (direction === "right" ? 1 : -1)];
    if (alvo) { alvo.focus({preventScroll: true}); alignShelf(alvo); return; }
    if (i >= 0 && direction === "right") return;
  }
  // Nas faixas do cabeçalho (ações, filtros rápidos) ←/→ ficam na própria faixa enquanto houver botão naquele lado.
  const faixa = ["cabecalho", "rapidos", "filtros"].includes(regionOf(current)) && (direction === "left" || direction === "right")
    ? others.filter(e => regionOf(e) === regionOf(current)) : null;
  const dentro = faixa ? faixa[pickNeighbor(current.getBoundingClientRect(), faixa.map(e => e.getBoundingClientRect()), direction)] : null;
  let best = dentro || others[pickNeighbor(current.getBoundingClientRect(), others.map(e => e.getBoundingClientRect()), direction)];
  if (best && regionOf(best) !== regionOf(current)) best = recallFocus(regionOf(best), nodes) || firstInShelf(best, nodes) || best;
  if (best) { best.focus({preventScroll: true}); if (best.closest(".shelf")) alignShelf(best); else best.scrollIntoView({block: "nearest", inline: "nearest"}); }
  // Sem botão para onde ir: ↑/↓ rolam a página (texto longo, lista de TXT) em vez de ficarem mortos; a cruz é o único controle da TV.
  else if (vertical && !inBar) scrollTarget(current).scrollBy({top: (direction === "down" ? 1 : -1) * innerHeight * .5, behavior: reduced() ? "instant" : "smooth"});
}
// Home/End: primeiro e último botão da região em foco (ou da página inteira).
export function jumpEdge(last) {
  const nodes = focusable(), region = regionOf(document.activeElement);
  const inRegion = nodes.filter(e => regionOf(e) === region), list = inRegion.length ? inRegion : nodes;
  const target = last ? list[list.length - 1] : list[0];
  target?.focus({preventScroll: true}); if (target?.closest(".shelf")) alignShelf(target); else target?.scrollIntoView({block: "center", inline: "nearest"});
}
export function page(direction) {
  const row = document.activeElement.closest?.(".shelf");
  const cards = [...(row || (state.kind === "home" ? $("home").querySelector(".shelf") : $("gallery")) || $("gallery")).querySelectorAll("button")]; if (!cards.length) return;
  const current = Math.max(0, cards.indexOf(document.activeElement));
  const first = cards[0].getBoundingClientRect();
  const columns = cards.filter(e => Math.abs(e.getBoundingClientRect().top - first.top) < 5).length;
  const height = innerHeight - document.querySelector("footer").getBoundingClientRect().height;
  const rows = Math.max(1, Math.floor(height / (first.height + 24)));
  const jump = state.kind === "home" ? Math.max(1, Math.floor((row?.clientWidth || innerWidth) / (first.width + 24))) : columns * rows;
  const target = cards[Math.max(0, Math.min(cards.length - 1, current + direction * jump))];
  target.focus({preventScroll: true}); if (target.closest(".shelf")) alignShelf(target); else target.scrollIntoView({block: "center"});
}
// Analógico direito: rola a área com foco (ficha, ferramenta, página, fileira de capas). A cruz só move o
// foco entre botões; num texto comprido não havia como subir/descer (pedido de 07/11/2026).
export function stickScroll(value, ms) {
  const dead = .25, magnitude = Math.abs(value);
  if (magnitude <= dead) return 0;
  return Math.sign(value) * ((magnitude - dead) / (1 - dead)) ** 1.5 * 1500 * Math.min(ms, 50) / 1000;
}
export function scrollTarget(start = document.activeElement, horizontal = false) {
  const [overflow, size, client] = horizontal ? ["overflowX", "scrollWidth", "clientWidth"] : ["overflowY", "scrollHeight", "clientHeight"];
  const scrollable = el => /(auto|scroll)/.test(getComputedStyle(el)[overflow]) && el[size] > el[client] + 1;
  for (let el = start; el && el !== document.body && el !== document.documentElement; el = el.parentElement)
    if (scrollable(el)) return el;
  const dialog = [...document.querySelectorAll("dialog[open]")].pop();
  if (dialog) return [dialog, ...dialog.querySelectorAll("*")].find(scrollable) || dialog;
  return document.scrollingElement || document.documentElement;
}
