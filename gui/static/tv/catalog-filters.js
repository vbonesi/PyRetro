/* Filtros da Biblioteca e dos Desejados: botão-resumo, fichas dos ativos e o painel lateral. */
import {$, button} from "./dom.js";
import {applyGlyphs} from "./input.js";
import {WISHLIST_STORES, state} from "./state.js";
import {ONDE, QUEM, SITUACOES, alternar, ativo, contagens, guardar, rotulo, vazio} from "./filtro.js";
import {modalOpen, pageOpen} from "./pages.js";
import {openFilterPanel} from "./panel.js";
import {ORDERS, currentOrder, norm} from "./library.js";
import {filtersChanged} from "./catalog.js";
// Filtros secundários (plataforma, gênero, ordem) e ações ficam em painéis laterais (panel.js): o cabeçalho só
// mostra um botão-resumo de cada, sem faixa com rolagem lateral.
const TITULOS = {library: "Buscar", wishlist: "Desejados", draw: "Sortear", home: "Destaques", apps: "Apps e stream", tools: "Ferramentas", stats: "Estatísticas"};
export function updateFilters() {
  const kind = state.kind, filterable = ["library", "wishlist"].includes(kind);
  // Cabeçalho de uma linha (Biblioteca/Desejados): título e contagem à esquerda; Filtro, Sortear, Ações e Situação à direita.
  $("filtro-open").hidden = $("draw-open").hidden = $("actions-open").hidden = !filterable;
  $("app-title").textContent = kind === "system" ? state.sistemaInfo?.nome || "PyRetro" : TITULOS[kind] || "PyRetro"; $("head-count").hidden = !filterable && kind !== "system";
  const n = state.f.onde.length + state.f.situacao.length + state.f.genero.length + (state.f.quem || []).length + (state.f.sem_outra ? 1 : 0) + (kind === "wishlist" && state.filter ? 1 : 0);
  $("filtro-open").textContent = `Filtro${n ? ` (${n})` : ""} ▾`;
  $("filterbar").hidden = !(filterable && (n || state.query));
  applyGlyphs();
  renderFichas();
}
// Fichas dos filtros ativos (cada uma tira a sua opção) e "Limpar".
function renderFichas() {
  const box = $("fichas"); box.replaceChildren();
  const loja = state.kind === "wishlist" && state.filter;
  if (!["library", "wishlist"].includes(state.kind) || (!ativo(state.f) && !state.f.sem_outra && !loja)) return;
  if (loja) { const b = button(`${state.filter === "sem" ? "Sem loja" : WISHLIST_STORES[state.filter] || state.filter} ⊖`, () => { state.filter = ""; filtersChanged(); $("filtro-open").focus(); }); b.className = "ficha"; b.title = "Tirar este filtro"; box.append(b); }
  for (const secao of ["onde", "situacao", "genero", "quem"])
    for (const id of state.f[secao]) { const b = button(`${rotulo(secao, id)} ⊖`, () => { setFiltro(alternar(state.f, secao, id)); $("filtro-open").focus(); }); b.className = "ficha"; b.title = "Tirar este filtro"; box.append(b); }
  if (state.f.sem_outra) { const b = button("Sem o que já tenho em outro ⊖", () => { setFiltro({...state.f, sem_outra: false}); $("filtro-open").focus(); }); b.className = "ficha"; b.title = "Tirar este filtro"; box.append(b); }
  const limpar = button("Limpar", () => { state.filter = ""; setFiltro(vazio()); $("filtro-open").focus(); }); limpar.className = "ficha limpar"; box.append(limpar);
}
function setFiltro(f) { state.f = f; guardar(state.kind, f); filtersChanged(); }
// Seções do painel Filtro: Onde jogar, Situação e Gênero, com a contagem de cada opção (core/filtro.contagens).
const lojaContagem = (items, id) => items.filter(g => id === "sem" ? !(g.lojas || []).length : (g.lojas || []).includes(id)).length;
function filtroSecoes() {
  // As contagens respeitam a busca ativa, como a lista (core/filtro.py aplica o texto).
  const q = norm(state.query), base = q ? state.items.filter(g => norm(g.name).includes(q)) : state.items;
  const c = contagens(base, state.f), f = state.f;
  const generos = [...new Set([...Object.keys(c.genero), ...f.genero])].sort((a, b) => a.localeCompare(b, "pt-BR"));
  const ordem = state.kind === "library" ? [{heading: "Ordem", secao: "ordem", items: ORDERS.map(([id, l]) => [id, l, currentOrder() === id])}] : [];
  const biblioteca = state.kind === "library", desejados = state.kind === "wishlist";
  const lojas = desejados ? [{heading: "Loja", secao: "loja", items: [...Object.entries(WISHLIST_STORES), ["sem", "Sem loja"]].map(([id, l]) => [id, `${l} (${lojaContagem(base, id)})`, state.filter === id])}] : [];
  const situacoes = desejados ? [] : SITUACOES.filter(([id]) => !(biblioteca && id === "quero"));
  // Ordem e Gênero no alto: ficavam no fim, a dezenas de toques.
  return [
    ...lojas,
    ...ordem,
    {heading: "Gênero", secao: "genero", items: generos.map(n => [n, `${n} (${c.genero[n] || 0})`, f.genero.includes(n)])},
    {heading: "Onde jogar", secao: "onde", items: ONDE.filter(([id]) => c.onde[id] > 0 || f.onde.includes(id)).map(([id, l]) => [id, `${l} (${c.onde[id]})`, f.onde.includes(id)])},
    ...(situacoes.length ? [{heading: "Situação", secao: "situacao", items: situacoes.map(([id, l]) => [id, `${l} (${c.situacao[id]})`, f.situacao.includes(id)])}] : []),
    {heading: "Quem joga", secao: "quem", items: QUEM.map(([id, l]) => [id, `${l} (${c.quem[id] || 0})`, (f.quem || []).includes(id)])}];
}
// Abre o painel de um filtro (plataforma, gênero, ordem) a partir do botão do cabeçalho ou do atalho X.
export function openFilter(which, from) {
  if (!["library", "wishlist"].includes(state.kind) || modalOpen() || pageOpen()) return false;
  if (which === "filtro") { openFilterPanel("Filtro", filtroSecoes, (secao, id) => { if (secao === "ordem") { state.order = id; filtersChanged(); } else if (secao === "loja") { state.filter = state.filter === id ? "" : id; filtersChanged(); } else setFiltro(alternar(state.f, secao, id)); }, () => { state.filter = ""; setFiltro(vazio()); }, from || $("filtro-open")); return true; }
  return false;
}
