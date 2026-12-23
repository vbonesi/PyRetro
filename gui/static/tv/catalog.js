import {api, cached, invalidate} from "./api.js";
import {gameCard} from "./cards.js";
import {$, button, report} from "./dom.js";
import {openGame} from "./game.js";
import {renderHome} from "./home.js";
import {glifos} from "./input.js";
import {applyPreferences} from "./settings.js";
import {WISHLIST_STORES, cardGames, collections, state} from "./state.js";
import {aplicar, guardado, vazio} from "./filtro.js";
import {rememberFocus} from "./focus.js";
import {inSidebar, renderSidebar} from "./sidebar.js";
import {openToolById, renderTools} from "./tools.js";
import {routeFor, replaceView, syncRoute} from "./router.js";
import {modalOpen, pageOpen} from "./pages.js";
import {openActionsPanel} from "./panel.js";
import {SORTERS, currentOrder, norm, normalizeView, quickTabs, statsLine, viewOf, visibleItems} from "./library.js";
import {atualizarContinuar, atualizarNestePc, continuarGuardado, nestePcGuardado, renderSystems} from "./systems.js";
import {cycleChip, gridItems, renderChips, showHero} from "./systemgrid.js";
import {doSistema} from "./sistemas.js";
import {updateFilters, openFilter} from "./catalog-filters.js";
import {podium, renderDraw, renderApps, renderStats} from "./catalog-views.js";
export {cycleChip};
// Um filtro da Biblioteca mudou: redesenha o cabeçalho e a seleção, e atualiza o endereço sem empilhar histórico.
export function filtersChanged() {
  platformTabs(); render();
  if (state.kind === "library") replaceView(routeFor("library", "", state.query, viewOf()));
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
export const semFiltro = () => ({f: vazio(), installed: false, query: ""});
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
// A Biblioteca não mostra o "quero" e os Desejados não mostram o que se tem: um jogo adicionado sem loja vai para os Desejados e a
// busca na Biblioteca não o achava. O resumo da busca conta o que a outra lista tem e leva até ela.
let avisoSeq = 0;
async function avisoOutraLista() {
  const marca = ++avisoSeq, {query, kind} = state;
  if (!query || !["library", "wishlist"].includes(kind)) return;
  const todos = await catalogoCompleto().catch(() => []);
  if (marca !== avisoSeq || state.query !== query || state.kind !== kind) return;
  const q = norm(query), desejos = kind === "library";
  const n = todos.filter(g => !!g.desejo === desejos && norm(g.name).includes(q)).length;
  if (!n) return;
  const outra = desejos ? "wishlist" : "library";
  const b = button(`Também ${desejos ? "nos Desejados" : "na Biblioteca"}: ${n.toLocaleString("pt-BR")}`, () => load(outra, "", {...semFiltro(), query}));
  b.dataset.outraLista = outra;
  $("search-summary").append(" · ", b);
}
// "Continuar" e "Neste PC" dos Sistemas: pedidos depois dos consoles (juntos se atrasam no servidor).
export async function conferirContinuar() {
  try {
    const home = await cached("/api/tv/home");
    if (state.kind !== "systems") return;
    state.continuar = home.continue || [];
    atualizarContinuar(state.continuar, verJogando);
  } catch (_) { /* sem o Continuar a tela continua inteira */ }
  try {
    const catalogo = await cached("/api/tv/catalog");
    if (state.kind !== "systems") return;
    state.nestePc = catalogo.filter(g => g.local).sort(SORTERS.recent);
    atualizarNestePc(state.nestePc, verNestePc);
  } catch (_) { /* idem sem o Neste PC */ }
}
const verJogando = () => openSystemCard({code: "jogando"});
const verNestePc = () => load("library", "", {quick: "local", ...semFiltro()});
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
    state.kind = kind; state.code = code; state.quick = view?.quick || "all"; state.filter = view?.filter || ""; state.chip = view?.chip || (kind === "system" ? "" : "todos");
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
      state.sistemas = await cached("/api/tv/systems").catch(() => state.sistemas);  // de novo depois de gravar: as pendências mudam
      const cartoes = (state.sistemas?.grupos || []).flatMap(g => g.cartoes);
      if (request !== state.request) return;
      if (cartoes.length && !cartoes.some(x => x.code === code)) { replaceView(routeFor("systems")); return load("systems"); }
      items = doSistema(await catalogoCompleto(), code).sort((a, b) => norm(a.name).localeCompare(norm(b.name), "pt-BR"));
      state.sistemaInfo = (state.sistemas?.grupos || []).flatMap(g => g.cartoes).find(c => c.code === code) || {code, nome: code};
      $("title").textContent = state.sistemaInfo.nome;
      // Sem chip no endereço, a grade abre nos instalados quando há algum.
      const temLocal = items.some(g => g.local);
      if (!state.chip || (state.chip === "instalados" && !temLocal)) state.chip = temLocal ? "instalados" : "todos";
      replaceView(routeFor("system", code, "", {chip: state.chip, order: state.order}));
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
  if (systems) { $("home").hidden = true; $("gallery").hidden = true; $("spotlight").hidden = true; $("spotlight-video").pause(); $("library-stats").hidden = true; return renderSystems(state.sistemas, openSystemCard, state.continuar ??= continuarGuardado(), verJogando, state.nestePc ??= nestePcGuardado(), verNestePc); }
  document.body.classList.toggle("home-screen", home);
  $("home").hidden = !home; $("gallery").hidden = home; $("spotlight").hidden = !home;
  if (!home) $("spotlight-video").pause();
  $("search-summary").textContent = state.query ? `Busca: ${state.query}` : "";
  avisoOutraLista();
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
