import {api, cached, invalidate} from "./api.js";
import {gameCard} from "./cards.js";
import {$, button, formatHours, report} from "./dom.js";
import {openGame} from "./game.js";
import {renderHome} from "./home.js";
import {applyGlyphs, glifos} from "./input.js";
import {applyPreferences} from "./settings.js";
import {RODA, WISHLIST_STORES, cardGames, collections, state} from "./state.js";
import {ATALHOS, ONDE, QUEM, SITUACOES, alternar, aplicar, ativo, contagens, guardado, guardar, rotulo, vazio} from "./filtro.js";
import {rememberFocus} from "./focus.js";
import {inSidebar, renderSidebar} from "./sidebar.js";
import {openToolById, renderTools} from "./tools.js";
import {routeFor, replaceView, syncRoute} from "./router.js";
import {modalOpen, pageOpen} from "./pages.js";
import {openActionsPanel, openChoicePanel, openFilterPanel} from "./panel.js";
import {ORDERS, currentOrder, norm, normalizeView, quickTabs, statsLine, viewOf, visibleItems} from "./library.js";
import {atualizarContinuar, continuarGuardado, renderSystems} from "./systems.js";
import {symbolBox} from "./icons.js";
import {cycleChip, gridItems, renderChips, showHero} from "./systemgrid.js";
export {cycleChip};
import {doSistema} from "./sistemas.js";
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
// Um filtro da Biblioteca mudou: redesenha o cabeçalho e a seleção, e atualiza o endereço sem empilhar histórico.
export function filtersChanged() {
  platformTabs(); render();
  if (state.kind === "library") replaceView(routeFor("library", "", state.query, viewOf()));
}
const drawChanged = () => { platformTabs(); render(); };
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
export function openActions(from) { if (!["library", "wishlist"].includes(state.kind) || modalOpen() || pageOpen()) return false; openActionsPanel(from || $("actions-open")); return true; }
function platformTabs() {
  updateFilters();
  const library = state.kind === "library";
  $("quick").hidden = !library;
  if (library) quickTabs(filtersChanged); else if (state.kind === "system") renderChips(systemChanged); else $("quick").replaceChildren();
}
export function collectionTabs() { renderSidebar(); }
// Chip ou ordem da grade do sistema mudou: redesenha e guarda no endereço sem empilhar histórico.
export function systemChanged() { platformTabs(); render(); replaceView(routeFor("system", state.code, "", {chip: state.chip, order: state.order})); }
// Resolve a chave da rota de uma ficha (#/jogo/<chave>) em qualquer coleção: chave do catálogo da TV, `pc:<id>` da
// Biblioteca (primeiro o item do catálogo com esse id, depois a Biblioteca e os Desejados) ou `<sistema>:<ROM>`.
export async function findGameByKey(key) {
  const catalog = await cached("/api/tv/catalog");
  const found = catalog.find(g => g.key === key || (g.code && (`${g.code}:${g.romName}` === key || `${g.code}:${g.name}` === key)));
  if (found) return found;
  const id = /^pc:(.+)$/.exec(key)?.[1];
  if (!id) return null;
  const owned = catalog.find(g => g.id === id);
  if (owned) return owned;
  const book = (await api("/api/library")).find(g => g.id === id);
  if (book) return libraryItem(book);
  const lists = await cached("/api/wishlist");
  for (const [source, label] of Object.entries(WISHLIST_STORES)) {
    const entry = (lists[source] || []).find(g => g.id === id);
    if (entry) return {...libraryItem(entry), platform: label, wishlist: source};
  }
  return null;
}
function libraryItem(g) {
  const item = {id: g.id, name: g.nome, platform: g.plataforma || "Biblioteca", cover: g.capa_url, tracking: g};
  if (g.rom_code) { item.code = g.rom_code; item.romName = g.nome; }
  return item;
}
// Memória de foco por rota (coleção + filtros): voltar a uma tela devolve o foco ao último card em que se estava.
const routeFocus = new Map();
const routeKey = () => routeFor(state.kind, state.code, state.query, viewOf());
// Cartões de lista e de estatística mostram um total: a lista abre sem o filtro guardado do Buscar (que continua salvo),
// senão o número do cartão não bate com o que aparece.
const semFiltro = () => ({f: vazio(), installed: false, query: ""});
// Cartão de lista (Jogando, Desejados) abre a tela que já existe; cartão de console abre a grade do sistema.
export function openSystemCard(c) {
  // B10: o foco vai à primeira capa, não ao chip.
  if (c.code === "jogando") return load("library", "", {quick: "playing", ...semFiltro()}).then(() => { if ($("quick").contains(document.activeElement)) $("gallery").querySelector("button")?.focus(); });
  if (c.code === "desejados") return load("wishlist", "", semFiltro());
  return load("system", c.code);
}
const DESEJADOS = "/api/filtro?lista=desejados&ids=1&itens=1";
// Biblioteca e Desejados num só conjunto (os desejos com `desejo: true`): é dele que cada sistema tira os seus jogos.
async function catalogoCompleto() {
  const [quero, catalogo, lists] = await Promise.all([cached(DESEJADOS), cached("/api/tv/catalog"), cached("/api/wishlist")]);
  const capas = new Map(Object.values(lists || {}).flat().map(g => [g.id, g.capa_url]));
  const ids = new Set(quero.ids || []), vistos = new Set(), out = [];
  for (const g of catalogo) { if (g.id && vistos.has(g.id)) continue; if (g.id) vistos.add(g.id); out.push(g.id && ids.has(g.id) ? {...g, desejo: true} : g); }
  for (const g of quero.itens || []) if (!vistos.has(g.id)) { vistos.add(g.id); out.push({...g, cover: capas.get(g.id) || g.cover, desejo: true}); }
  return out;
}
// "Continuar" dos Sistemas: pedido depois dos consoles (os dois juntos se atrasam no servidor).
export async function conferirContinuar() {
  try {
    const home = await cached("/api/tv/home");
    if (state.kind !== "systems") return;
    state.continuar = home.continue || [];
    atualizarContinuar(state.continuar, verJogando);
  } catch (_) { /* sem o Continuar a tela continua inteira */ }
}
const verJogando = () => openSystemCard({code: "jogando"});
function saveRouteFocus() {
  const card = document.activeElement?.closest?.("#gallery .game, #home .game, #systems .game");
  if (card?.dataset.key) routeFocus.set(routeKey(), {key: card.dataset.key, shelf: card.closest("[data-shelf]")?.dataset.shelf || ""});
}
function remembered() {
  const saved = routeFocus.get(routeKey()); if (!saved) return null;
  const cards = [...document.querySelectorAll("#gallery .game, #home .game, #systems .game")].filter(c => c.dataset.key === saved.key);
  return cards.find(c => (c.closest("[data-shelf]")?.dataset.shelf || "") === saved.shelf) || cards[0] || null;
}
export async function load(kind = state.kind, code = "", view) {
  ({kind, code, view} = normalizeView(kind, code, view));
  saveRouteFocus();
  const request = ++state.request;
  if (/^(Sessão encerrada|O emulador encerrou)/.test($("play-status").textContent)) report("", false, "play-status");
  if (view?.query !== undefined) state.query = view.query; else if (kind !== state.kind) state.query = "";
    state.kind = kind; state.code = code; state.quick = view?.quick || "all"; state.filter = view?.filter || ""; state.chip = view?.chip || "todos";
  state.f = !["library", "wishlist"].includes(kind) ? vazio() : view?.genre ? {...vazio(), genero: [view.genre]} : view?.f || guardado(kind);
  // Biblioteca não tem "Quero" e os Desejados já são todo quero: filtros guardados com essa situação não valem mais.
  if (kind === "library") state.f = {...state.f, situacao: state.f.situacao.filter(x => x !== "quero")};
  if (kind === "wishlist") state.f = {...state.f, situacao: []};
  state.order = view?.order || ""; state.system = view?.system || "";
  if (view && view.installed !== undefined) state.installedOnly = !!view.installed;
  syncRoute(routeFor(kind, state.code, state.query, kind === "system" ? {chip: state.chip, order: state.order} : viewOf()));
  state.items = []; collectionTabs(); platformTabs(); render();
  $("title").textContent = kind === "system" ? (state.sistemas?.grupos || []).flatMap(g => g.cartoes).find(c => c.code === code)?.nome || code : collections.find(x => x[0] === kind)?.[1] || "Biblioteca";
  $("installed-only").hidden = kind !== "library";
  for (const id of ["wishlist-add-psn", "wishlist-add-xbox", "wishlist-add-switch", "wishlist-add-switch2", "wishlist-steam"]) { $(id).hidden = kind !== "wishlist"; $(id).dataset.confirm = ""; }
  $("stats-open").hidden = kind !== "library"; $("draw-open").hidden = !["library", "wishlist"].includes(kind); $("add-open").hidden = kind !== "library";
  $("wishlist-steam").textContent = "Steam";
  report("Carregando catálogo…");
  try {
    let items;
    if (kind === "systems") {
      const data = await cached("/api/tv/systems");
      if (request !== state.request) return;
      state.sistemas = data; items = [];
    } else if (kind === "system") {
      if (!state.sistemas) state.sistemas = await cached("/api/tv/systems").catch(() => null);
      const cartoes = (state.sistemas?.grupos || []).flatMap(g => g.cartoes);
      if (request !== state.request) return;
      if (cartoes.length && !cartoes.some(x => x.code === code)) { replaceView(routeFor("systems")); return load("systems"); }
      items = doSistema(await catalogoCompleto(), code).sort((a, b) => norm(a.name).localeCompare(norm(b.name), "pt-BR"));
      state.sistemaInfo = (state.sistemas?.grupos || []).flatMap(g => g.cartoes).find(c => c.code === code) || {code, nome: code};
      $("title").textContent = state.sistemaInfo.nome;
    } else if (kind === "home") {
      const home = await api("/api/tv/home");
      if (request !== state.request) return;
      state.home = home; applyPreferences(home.preferences || state.preferences); items = [];
    } else if (kind === "library") {
      // Um só catálogo: PC, ROMs leves e pesadas e Switch, cada jogo uma vez (a chave do catálogo é a chave canônica das rotas).
      // Biblioteca = tenho + joguei: o que é "quero" (estado efetivo, calculado no servidor) mora só nos Desejados.
      const [catalogo, quero] = await Promise.all([cached("/api/tv/catalog"), cached(DESEJADOS).catch(() => ({ids: []}))]);
      const ids = new Set(quero.ids || []);
      items = catalogo.filter(g => !(g.id && ids.has(g.id)));
      if (state.system && !state.filter) state.filter = items.find(g => g.code === state.system)?.platform || "";
    } else if (kind === "apps") {
      items = await api("/api/tv/apps");
    } else if (kind === "wishlist") {
      // Desejados = todo card "quero" (o servidor decide, /api/filtro?lista=desejados), com ou sem loja. A "Loja" vem das fontes
      // `wishlist:*` do card (Steam, PS4, Xbox, Switch, Switch 2); sem nenhuma é "Sem loja".
      const [lists, quero, catalogo] = await Promise.all([cached("/api/wishlist"), cached(DESEJADOS), cached("/api/tv/catalog")]);
      const ids = new Set(quero.ids || []), vistos = new Set(), lojasDe = fontes => (fontes || []).filter(f => f.startsWith("wishlist:")).map(f => f.slice(9));
      items = [];
      for (const g of catalogo) if (g.id && ids.has(g.id) && !vistos.has(g.id)) { vistos.add(g.id); items.push({...g, lojas: lojasDe(g.tracking?.fontes)}); }
      for (const [source, label] of Object.entries(WISHLIST_STORES))
        for (const g of lists[source] || []) if (ids.has(g.id) && !vistos.has(g.id)) { vistos.add(g.id); items.push({...libraryItem(g), platform: label, wishlist: source, lojas: lojasDe(g.fontes)}); }
      items.sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
    } else if (kind === "stats") {
      const [stats, library, wishlist] = await Promise.all([api("/api/estatisticas"), api("/api/library"), api("/api/wishlist")]);
      if (request !== state.request) return;
      state.stats = {...stats, library: library.filter(g => !g.oculto), desejados: Object.values(wishlist).reduce((n, list) => n + list.length, 0)}; items = [];
    } else if (kind === "draw") {
      items = [];
    } else items = [];
    if (request !== state.request) return;
    state.items = items; platformTabs(); render();
    if (kind === "systems") conferirContinuar();
    if (kind === "library") replaceView(routeFor("library", "", state.query, viewOf()));
    // Quem escolheu o destino pela barra continua nela (→ entra no conteúdo); de fora (voltar, recarga) o foco vai ao conteúdo.
    const fromSidebar = inSidebar(), back = remembered();
    if (back) rememberFocus(back);
    if (kind === "systems") { if (!fromSidebar) (back || $("systems").querySelector("button"))?.focus({preventScroll: true}); if (!back) window.scrollTo(0, 0); }
    else if (kind === "home") { if (!fromSidebar) (back || ($("spotlight").hidden ? $("home").querySelector("button") : $("spotlight-open")))?.focus({preventScroll: !!back && !back.closest(".shelf")}); if (!back) window.scrollTo(0, 0); }
    else if (!fromSidebar) (back || (kind === "library" ? $("quick").querySelector('[aria-pressed="true"]') : $("gallery").querySelector("button")))?.focus();
    // Nenhuma rota abre com o foco perdido: sem alvo no conteúdo, o foco cai no destino atual da barra lateral.
    const a = document.activeElement;
    if (!a || a === document.body || !a.isConnected || !a.getClientRects().length) ($("destinations").querySelector('[aria-current="page"]') || $("destinations").querySelector("button"))?.focus();
  } catch (error) { if (request === state.request) report(`Não foi possível carregar: ${error.message}. Selecione o destino para tentar novamente.`, true); }
}
// Redesenhar recria os cartões (download que termina, sessão encerrada, jogo que sai da lista): o foco volta ao mesmo
// jogo, ou à mesma posição quando ele saiu, em vez de cair fora e a próxima seta ir para a barra lateral.
const CARTOES = "#gallery .game, #home .game, #systems .game";
export function render() {
  const antes = document.activeElement?.closest?.(CARTOES);
  const marca = antes && {key: antes.dataset.key, shelf: antes.closest("[data-shelf]")?.dataset.shelf, indice: [...document.querySelectorAll(CARTOES)].indexOf(antes)};
  desenhar();
  if (!antes || antes.isConnected) return;
  const cartoes = [...document.querySelectorAll(CARTOES)], mesmos = cartoes.filter(c => marca.key && c.dataset.key === marca.key);
  (mesmos.find(c => c.closest("[data-shelf]")?.dataset.shelf === marca.shelf) || mesmos[0] || cartoes[Math.min(marca.indice, cartoes.length - 1)])?.focus({preventScroll: true});
}
function desenhar() {
  const home = state.kind === "home", systems = state.kind === "systems";
  document.body.classList.toggle("systems-screen", systems); document.body.classList.toggle("system-grid", state.kind === "system");
  $("system-hero").hidden = state.kind !== "system";
  $("systems").hidden = !systems;
  if (systems) { $("home").hidden = true; $("gallery").hidden = true; $("spotlight").hidden = true; $("spotlight-video").pause(); $("library-stats").hidden = true; return renderSystems(state.sistemas, openSystemCard, state.continuar ??= continuarGuardado(), verJogando); }
  document.body.classList.toggle("home-screen", home);
  $("home").hidden = !home; $("gallery").hidden = home; $("spotlight").hidden = !home;
  if (!home) $("spotlight-video").pause();
  $("search-summary").textContent = state.query ? `Busca: ${state.query}` : "";
  $("installed-only").setAttribute("aria-pressed", String(state.installedOnly));
  $("library-stats").hidden = true;
  if (home) return renderHome();
  if (state.kind === "apps") return renderApps();
  if (state.kind === "stats") return renderStats();
  if (state.kind === "tools") return renderTools();
  const library = state.kind === "library";
  if (state.kind === "draw") return renderDraw();
  if (state.kind === "system") return renderSystemGrid();
  const items = listItems();
  $("head-count").textContent = `· ${items.length.toLocaleString("pt-BR")} ${items.length === 1 ? "jogo" : "jogos"}`;
  const gallery = $("gallery"); gallery.replaceChildren();
  if (library) { $("library-stats").hidden = false; $("library-stats").textContent = statsLine(state.items); }
  if (library && state.quick === "ranking" && currentOrder() === "nota" && items.length) {
    gallery.append(podium(items));
    for (const g of items.slice(3)) gallery.append(gameCard(g));
  } else for (const g of items) gallery.append(gameCard(g));
  report(items.length ? "" : state.quick === "favorites" ? `Escolha um jogo e pressione ${glifos().X} para guardar nos favoritos.` : "Nenhum jogo nesta seleção.");
}
// Grade de um sistema: chips, ordem e a capa em foco ao lado (systemgrid.js).
function renderSystemGrid() {
  const items = gridItems(), gallery = $("gallery"); gallery.replaceChildren();
  $("head-count").hidden = false; $("head-count").textContent = `· ${items.length.toLocaleString("pt-BR")} ${items.length === 1 ? "jogo" : "jogos"}`;
  for (const g of items) gallery.append(gameCard(g));
  const focused = cardGames.get(document.activeElement?.closest?.("#gallery .game"));
  showHero(focused || items[0]);
  report(items.length ? "" : "Nenhum jogo nesta seleção.");
}
// Top 3 da seleção atual (depois de filtro e busca); 2-1-3 em tela larga, 1-2-3 em retrato (CSS).
function podium(ranked) {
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
// Lista que a tela mostra agora (filtro único, busca, plataforma do card e "só neste PC"): é dela que o sorteia.
function listItems() {
  if (state.kind === "library") return visibleItems();
  return aplicar(state.items, state.f).filter(g => (!state.filter || (state.kind === "wishlist" ? (state.filter === "sem" ? !(g.lojas || []).length : (g.lojas || []).includes(state.filter)) : g.platform === state.filter)) && (!state.query || norm(g.name).includes(norm(state.query))));
}
// Sortear desta lista: um card da seleção atual (nunca fora dela; entradas de coleção do Ranking não entram, só cards).
export async function drawFromList() {
  if (state.busy || !["library", "wishlist"].includes(state.kind)) return;
  const pool = listItems().filter(g => !g.parent);
  if (!pool.length) return report("Nenhum jogo nesta seleção para sortear.", true);
  const game = pool[Math.floor(Math.random() * pool.length)];
  // Vindo do painel Ações, ele só fecha (e devolve o foco ao botão do topo) depois do clique: espera para o card sorteado ficar com o foco.
  if (modalOpen()) await new Promise(resolve => setTimeout(resolve, 0));
  const card = [...$("gallery").querySelectorAll(".game")].find(c => cardGames.get(c) === game);
  card?.scrollIntoView({block: "center"}); card?.focus();
  report(`Sorteado entre ${pool.length} ${pool.length === 1 ? "jogo" : "jogos"} desta lista: ${game.name}.`);
  if (!modalOpen() && !pageOpen()) openGame(game, card);
}
// Página Sortear: grade de atalhos que só preenchem o filtro de uma tela e sorteiam dela.
function renderDraw() {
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
function renderApps() {
  $("gallery").replaceChildren(...state.items.map(g => {
    const card = button(g.name, () => launchApp(g)); card.className = "game system-card"; return card;
  }));
  report("Escolha um aplicativo para abrir.");
}
// Estatísticas: os números da web em cartões; cada um leva à coleção que explica o número.
function renderStats() {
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
export async function reloadSelection(origin) {
  const {kind, code, filter, quick, order, f} = state;
  invalidate();
  await load(kind, code, ["library", "wishlist"].includes(kind) ? {quick, filter, order, f} : undefined);
  if (state.kind !== kind) return;
  if (kind !== "library") { state.filter = filter; platformTabs(); render(); }
  (origin?.getClientRects().length ? origin : $("actions-open"))?.focus();
}
$("installed-only").onclick = () => { state.installedOnly = !state.installedOnly; filtersChanged(); $("installed-only").focus(); };
$("stats-open").onclick = () => load("stats");
$("draw-open").onclick = () => drawFromList();
$("add-open").onclick = () => openToolById("adicionar");
$("refresh").onclick = () => reloadSelection($("refresh"));
$("filtro-open").onclick = () => openFilter("filtro");
$("actions-open").onclick = () => openActions();
