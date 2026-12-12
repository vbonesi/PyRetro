import {api, cached, invalidate, refreshCsrf} from "./api.js";
import {setDetailCover} from "./cover-frame.js";
import {fillBadges, refreshBadges} from "./cards.js";
import {render} from "./catalog.js";
import {$, arm, button, confirmButton, disarm, formatTime, heading, report, row} from "./dom.js";
import {openTextEntry} from "./search.js";
import {updateFavoriteButton} from "./favorites.js";
import {gameRoute, pushOverlay} from "./router.js";
import {closePage, openPage} from "./pages.js";
import {showSpotlight} from "./home.js";
import {playDownloaded, refreshHomeAfterPlay, refreshPlayOptions} from "./play.js";
import {TEXTURE_SYSTEMS, WISHLIST_STORES, edicoesRetro, jogoDaEdicao, posseTexto, state, ui} from "./state.js";
let returnFocus, returnIndex, returnGameKey, fichaPronta;
// Fichas abertas de dentro de outra (jogo de coleção ou edição retrô): B volta à de cima, no botão de origem.
const pilha = [];
export function openGame(g, origin = document.activeElement, voltando = false) {
  if (g.parent) g = g.parent;  // item de ranking de dentro de uma coleção abre a ficha da coleção
  if (!voltando) {
    if ($("details").open && origin && $("details").contains(origin)) pilha.push({g: state.selected, returnFocus, returnIndex, returnGameKey, botao: origin.dataset?.ficha});
    else pilha.length = 0;
  }
  returnFocus = origin; returnIndex = [...$("gallery").children].indexOf(returnFocus); state.selected = g;
  returnGameKey = origin?.dataset?.key;
  if (!voltando) pushOverlay(gameRoute(chaveDaFicha(g)));
  state.draft = {iniciado: !!g.tracking.iniciado, finalizado: !!g.tracking.finalizado, platinado: !!g.tracking.platinado, nota: g.tracking.nota ?? null};
  $("game-title").textContent = g.name; // Na ficha há espaço para o nome por extenso (sem o "Fabricante - " dos DATs); o ícone já traz a sigla.
  $("game-platform").textContent = g.platform?.includes(" - ") ? plataformaInfo(g.code, g.platform).name : g.platform;
  if (g.platform) $("game-platform").prepend(plataformaIcone(plataformaInfo(g.code, g.platform)));
  fillBadges($('game-badges'), g);
  const textureCode = TEXTURE_SYSTEMS[g.code];
  $("textures-toggle").hidden = !textureCode; $("textures-fields").hidden = true; $("textures-toggle").setAttribute("aria-expanded", "false");
  setDetailCover(g.cover);
  $("spotlight-video").pause(); $("time-fields").hidden = true; $("media-fields").hidden = true;
  $("game-synopsis").textContent = g.tracking?.sinopse || ''; $("game-synopsis").hidden = !g.tracking?.sinopse;
  $("game-time").textContent = g.playtime?.seconds ? `${formatTime(g.playtime.seconds)} em ${g.playtime.sessions} sessão(ões) registrada(s).` : 'Ainda sem tempo registrado neste PC.';
  $("detail-video").pause(); $("detail-video").hidden = !g.media?.video;
  $("detail-video").removeAttribute('src'); if (g.media?.video) $("detail-video").src = g.media.video;
  $("saves-toggle").hidden = !g.code; $("saves-fields").hidden = true; $("saves-fields").replaceChildren(); $("saves-toggle").setAttribute("aria-expanded", "false");
  state.edits = {}; $("edit-fields").hidden = true; $("cover-fields").hidden = true; $("genre-list").hidden = true;
  $("edit-toggle").setAttribute("aria-expanded", "false"); $("cover-toggle").setAttribute("aria-expanded", "false");
  $("cover-toggle").hidden = !g.code && !g.id; $("edit-toggle").hidden = !g.code && !g.id;
  $("wishlist-actions").hidden = !g.wishlist; $("onde-actions").hidden = !g.id || !!g.code;
  const light = state.light.some(x => x.code === g.code);
  $("rom-rename").hidden = !g.code || !(light ? g.cover : g.local); $("rom-delete").hidden = !g.code || !(light || g.local);
  $("decompose").hidden = !g.id || !!g.code || !!g.wishlist;
  $("rom-remove").hidden = !g.code || !(g.local || g.downloadName || g.driveName);
  // Desejado ainda não é seu: sem favorito, tempo, mídia ou progresso.
  for (const id of ["favorite", "time-toggle", "media-toggle", "progress-toggle", "game-time"]) $(id).hidden = !!g.wishlist;
  // Port é marca de jogo antigo que ganhou versão nova: num card de console atual o botão só confunde (aparece se já marcado).
  const moderno = !g.code && /switch|playstation 4|^ps4$|xbox/i.test(g.platform || "");
  $("port-toggle").hidden = (!g.id && !g.code) || (moderno && !g.tracking?.port && !g.recomp); updatePortButton(g);
  for (const id of ["wishlist-bought", "wishlist-remove", "rom-delete", "download"]) disarm($(id));
  updateFavoriteButton(g); $("progress-fields").hidden = true; $("progress-toggle").setAttribute("aria-expanded", "false");
  report("", false, "detail-status"); renderTracking();
  $("download").hidden = !g.downloadName; $("download").textContent = "⬇ Baixar para este PC";
  $("download").disabled = !!state.download;
  $("more-menu").hidden = true; $("more-toggle").setAttribute("aria-expanded", "false"); organizarMais();
  openPage($("details")); $(g.wishlist ? "wishlist-bought" : "close").focus();  // desejado: a ação principal é "Comprado"
  if (g.wishlist) { $("play-actions").replaceChildren(); $("play-hint").textContent = `Na sua lista de desejos (${WISHLIST_STORES[g.wishlist]}). Comprou? Marque "Comprado" e ele entra na Biblioteca.`; }
  else refreshPlayOptions(g);
  fichaPronta = Promise.all([renderEdicoes(g), renderColecao(g)]);
  const posse = posseTexto(g.tracking);
  $("tenho-em").textContent = posse; $("tenho-em").hidden = !posse;
}
// Coleção: cada jogo de dentro tem o próprio progresso (nota, finalizado, tempo), editado por ✎ e gravado em /api/colecao/progresso.
const progressoTexto = (p = {}) => [p.nota != null ? `★ ${String(p.nota).replace(".", ",")}` : "sem nota", p.finalizado ? "✓ finalizado" : p.iniciado ? "jogando" : "", p.tempo ? `${p.tempo}` : ""].filter(Boolean).join(" · ");
// Os jogos retrô de dentro vêm do catálogo inteiro: a grade de um sistema (e outras listas) só traz uma parte dele.
async function comCatalogo(g, edicoes, desenhar) {
  desenhar(state.items);
  if (edicoes.every(e => jogoDaEdicao(state.items, g, e))) return;
  try {
    const catalogo = await cached("/api/tv/catalog");
    if (state.selected === g && $("details").open) desenhar([...state.items, ...catalogo]);
  } catch (_) { /* sem o catálogo ficam só os botões que a lista já resolve */ }
}
// Redesenha uma caixa da ficha sem perder o foco que estava nela.
function trocar(box, ...filhos) {
  const marca = box.contains(document.activeElement) ? document.activeElement.dataset.ficha : null;
  box.replaceChildren(...filhos);
  if (marca) box.querySelector(`[data-ficha="${CSS.escape(marca)}"]`)?.focus();
}
function botaoFicha(texto, marca, acao) { const b = button(texto, () => acao(b)); b.dataset.ficha = marca; return b; }
function renderColecao(g) {
  const box = $("colecao-itens"), itens = g.id && !g.code && g.tracking?.tipo_card === "colecao" ? (g.tracking.edicoes || []).filter(e => e.tipo === "item") : [];
  box.hidden = !itens.length;
  return comCatalogo(g, edicoesRetro({tracking: {edicoes: itens}}), catalogo => trocar(box, ...(itens.length ? [heading("Jogos da coleção")] : []), ...itens.map(e => {
    // Uma lista só: nome (plataforma), progresso, ✎ e, quando há ROM retrô no Drive, ▶ que abre o jogo para baixar e jogar.
    const jogo = edicoesRetro({tracking: {edicoes: [e]}}).length ? jogoDaEdicao(catalogo, g, e) : null;
    const linha = row(`${e.nome}${e.plataforma ? ` (${e.plataforma})` : ""}: ${progressoTexto(e.progresso)}`,
      ...(jogo ? [botaoFicha("▶ Jogar", `jogar:${e.nome}`, b => openGame(jogo, b))] : []), botaoFicha("✎ Editar", `editar:${e.nome}`, () => editarItem(g, e, linha)),
      ...(e.id ? [tirarDaColecao(g, e)] : []));
    return linha;
  })));
}
// 12/12/2026: jogo que entrou na coleção por engano volta a ser card próprio (core/edicoes.py:separar). Só a entrada que
// veio de um card (tem id); a confirmação é o segundo A no mesmo botão.
function tirarDaColecao(g, e) {
  const b = confirmButton("Tirar da coleção", "Confirmar: tirar", async () => {
    try {
      await api("/api/colecao/separar", {id: g.id, entrada: e.id});
      g.tracking.edicoes = (g.tracking.edicoes || []).filter(x => x !== e);
      await renderColecao(g);
      $("colecao-itens").querySelector("button")?.focus();
      report(`${e.nome}${e.plataforma ? ` (${e.plataforma})` : ""} saiu da coleção e voltou a ter card próprio.`, false, "detail-status");
    } catch (err) { report(err.message, true, "detail-status"); }
  });
  b.dataset.ficha = `tirar:${e.id}`;
  return b;
}
function editarItem(g, e, linha) {
  const p = {...(e.progresso || {})};
  $("colecao-itens").querySelector(".editor-colecao")?.remove();
  const painel = document.createElement("div"); painel.className = "actions editor-colecao";
  const desenha = () => painel.replaceChildren(
    button(`Nota: ${p.nota ?? "—"}`, () => openTextEntry(`Nota de ${e.nome} (0 a 11)`, p.nota ?? "", v => { p.nota = v === "" ? null : Number(String(v).replace(",", ".")); desenha(); })),
    button(`Finalizado: ${p.finalizado ? "sim" : "não"}`, () => { p.finalizado = !p.finalizado; if (p.finalizado) p.iniciado = true; desenha(); }),
    button(`Tempo: ${p.tempo || "—"}`, () => openTextEntry(`Tempo de ${e.nome} (hh:mm:ss)`, p.tempo || "", v => { p.tempo = v || null; desenha(); })),
    button("Salvar", async () => {
      try {
        const r = await api("/api/colecao/progresso", {id: g.id, entrada: e.nome, campos: {nota: p.nota ?? null, finalizado: !!p.finalizado, iniciado: !!p.iniciado, tempo: p.tempo || null}});
        e.progresso = r.progresso; renderColecao(g); report(`${e.nome}: progresso salvo.`, false, "detail-status");
      } catch (err) { report(err.message, true, "detail-status"); }
    }),
    button("Cancelar", () => painel.remove()));
  linha.after(painel); desenha(); painel.querySelector("button")?.focus();
}
function renderEdicoes(g) {
  const box = $("edicoes-actions"), edicoes = g.code || g.tracking?.tipo_card === "colecao" ? [] : edicoesRetro(g);
  return comCatalogo(g, edicoes, catalogo => {
    const itens = edicoes.map(e => [e, jogoDaEdicao(catalogo, g, e)]).filter(([, j]) => j);
    trocar(box, ...itens.map(([e, j]) => botaoFicha(`▶ ${e.nome} (${e.plataforma || j.code})`, `edicao:${e.nome}:${e.plataforma || j.code}`, b => openGame(j, b))));
    box.hidden = !itens.length;
  });
}
$("progress-toggle").onclick = () => {
  $("progress-fields").hidden = !$("progress-fields").hidden;
  $("progress-toggle").setAttribute("aria-expanded", String(!$("progress-fields").hidden));
  if (!$("progress-fields").hidden) $("tracking").querySelector("button")?.focus();
};
function renderTracking() {
  const fields = [["iniciado", "Iniciado"], ["finalizado", "Finalizado"], ["platinado", "Platinado"]];
  $("tracking").replaceChildren(...fields.map(([key, label], index) => button(label, () => {
    const value = !state.draft[key];
    fields.forEach(([field], i) => { if (value ? i <= index : i >= index) state.draft[field] = value; });
    renderTracking(); $("tracking").children[index].focus();
  }, state.draft[key])));
  const rating = $("rating"); rating.textContent = state.draft.nota == null ? "Sem nota" : notaEspecial(state.draft.nota) ? "11 ✦" : state.draft.nota.toFixed(1).replace(".", ",");
  rating.style.color = notaColor(state.draft.nota) || "";
}
function adjustRating(delta) {
  if (state.busy) return;
  state.draft.nota = notaPasso(state.draft.nota, delta); renderTracking();
}
$("rating-down").onclick = () => adjustRating(-1);
$("rating-up").onclick = () => adjustRating(1);
$("rating-fine-down").onclick = () => adjustRating(-0.1);
$("rating-fine-up").onclick = () => adjustRating(0.1);
$("rating-clear").onclick = () => { state.draft.nota = null; renderTracking(); };
// Fechar pela interface volta uma entrada do histórico (a ficha tem endereço); o tratamento de rota do
// tv.js chama hideGame direto quando o voltar vem do navegador.
export function closeGame() {
  if (state.busy) return;
  hideGame();
  if (/^#\/jogo\//.test(location.hash)) history.back();
}
// B e "← Voltar": de uma ficha aberta por outra, volta à anterior; da primeira, fecha.
export function backGame() {
  if (state.busy) return;
  const anterior = pilha.pop();
  if (!anterior) return closeGame();
  reabrir(anterior);
  if (/^#\/jogo\//.test(location.hash)) history.back();
}
const chaveDaFicha = g => g.key || (g.id ? `pc:${g.id}` : `${g.code}:${g.romName}`);
function reabrir(anterior) {
  openGame(anterior.g, anterior.returnFocus, true);
  ({returnFocus, returnIndex, returnGameKey} = anterior);
  const focar = () => { if (anterior.botao && state.selected === anterior.g) $("details").querySelector(`[data-ficha="${CSS.escape(anterior.botao)}"]`)?.focus(); };
  focar(); fichaPronta.then(focar);
}
// Voltar do navegador (Alt+←) com uma ficha aberta de dentro de outra: o endereço já voltou para a de baixo, então a
// tela volta junto, sem outro history.back (revisão #12). Devolve true se tratou.
export function seguirRotaDaFicha(key) {
  if (!$("details").open || !state.selected || chaveDaFicha(state.selected) === key) return false;
  const anterior = pilha[pilha.length - 1];
  if (!anterior || chaveDaFicha(anterior.g) !== key) return false;
  pilha.pop(); reabrir(anterior);
  return true;
}
// B na ficha: primeiro fecha o que está por cima (formulário, painel ou menu) e devolve o foco ao botão que o abriu.
const PAINEIS = [["genre-list"], ["time-fields", "time-toggle"], ["media-fields", "media-toggle"], ["saves-fields", "saves-toggle"], ["edit-fields", "edit-toggle"],
  ["cover-fields", "cover-toggle"], ["textures-fields", "textures-toggle"], ["progress-fields", "progress-toggle"], ["more-menu", "more-toggle"]];
export function closeFichaPanel() {
  const editor = $("colecao-itens").querySelector(".editor-colecao");
  if (editor) { const origem = editor.previousElementSibling?.querySelector('[data-ficha^="editar:"]'); editor.remove(); origem?.focus(); return true; }
  const abertos = PAINEIS.filter(([id]) => $(id).getClientRects().length), foco = document.activeElement;
  const alvo = abertos.find(([id]) => $(id).contains(foco)) || abertos.find(([, toggle]) => toggle && foco === $(toggle)) || abertos[0];
  if (!alvo) return false;
  const [id, toggle] = alvo; $(id).hidden = true;
  // Painéis de dentro (os minutos dentro do Progresso) fecham junto: senão reabrem já expandidos (revisão #13).
  for (const [dentro, seu] of PAINEIS) if (dentro !== id && $(id).contains($(dentro))) { $(dentro).hidden = true; if (seu) $(seu).setAttribute("aria-expanded", "false"); }
  if (!toggle) { $("edit-list").querySelector(`[data-field="${$(id).dataset.campo}"]`)?.focus(); return true; }
  if ($(toggle).hasAttribute("aria-expanded")) $(toggle).setAttribute("aria-expanded", "false");
  ($(toggle).getClientRects().length ? $(toggle) : $("close")).focus();
  return true;
}
export function hideGame() {
  pilha.length = 0;
  $("detail-video").pause();
  closePage($("details"));
  if (state.kind === 'home' && ui.spotlightGame) showSpotlight(ui.spotlightGame);
  const matching = [...document.querySelectorAll("#home .game,#gallery .game")].find(c => c.dataset.key === returnGameKey);
  (returnFocus?.isConnected ? returnFocus : matching || $("gallery").children[Math.max(0, returnIndex)] || $("home").querySelector("button") || $("destinations").querySelector("button"))?.focus();
}
// "⋯ Mais" guarda o que é raro (mídia, baixar, remover, apagar); confirmações que dependem de um botão do menu o abrem.
export function showMoreMenu(show = true) { organizarMais(); show = show && !$("more-toggle").hidden; $("more-menu").hidden = !show; $("more-toggle").setAttribute("aria-expanded", String(show)); }
// Com um item só, "⋯ Mais" seria um toque a mais para nada: o botão vai direto para a fileira.
const RAROS = ["media-toggle", "download", "rom-remove", "rom-delete"];
function organizarMais() {
  const visiveis = RAROS.filter(id => !$(id).hidden), unico = visiveis.length === 1 && visiveis[0] === "media-toggle";
  const foco = document.activeElement;
  if (unico) $("secondary").insertBefore($("media-toggle"), $("more-toggle"));
  else $("more-menu").prepend($("media-toggle"));
  $("more-toggle").hidden = unico || !visiveis.length;
  if (unico) $("more-menu").hidden = true;
  if (foco === $("media-toggle") && foco.getClientRects().length) foco.focus();
}
// O que decide o menu muda depois (opções de jogo que revelam o Baixar, download que o esconde).
const olho = new MutationObserver(organizarMais);
for (const id of RAROS) olho.observe($(id), {attributes: true, attributeFilter: ["hidden"]});
$("more-toggle").onclick = () => { showMoreMenu($("more-menu").hidden); if (!$("more-menu").hidden) $("more-menu").querySelector("button:not([hidden])")?.focus(); };
$("time-toggle").onclick = () => {
  $("time-fields").hidden = !$("time-fields").hidden;
  // Com o controle o campo numérico não se digita: o foco vai ao "+5".
  if (!$("time-fields").hidden) $(document.body.dataset.input === "pad" ? "time-more" : "time-minutes").focus();
};
for (const [id, passo] of [["time-less", -5], ["time-more", 5]]) $(id).onclick = () => {
  const campo = $("time-minutes"), atual = Number(campo.value) || 0;
  campo.value = String(Math.max(1, Math.min(1440, passo > 0 ? Math.floor(atual / 5) * 5 + 5 : Math.ceil(atual / 5) * 5 - 5)));
};
$("media-toggle").onclick = () => { $("media-fields").hidden = !$("media-fields").hidden; };
$("time-save").onclick = async () => {
  const g = state.selected; if (state.busy || !g?.key) return;
  state.busy = true;
  try { g.playtime = await api('/api/tv/playtime', {key:g.key,minutes:Number($("time-minutes").value)}); $("game-time").textContent = `${formatTime(g.playtime.seconds)} em ${g.playtime.sessions} sessão(ões) registrada(s).`; refreshBadges(g); report('Tempo registrado.',false,'detail-status'); await refreshHomeAfterPlay(); }
  catch(error) { report(error.message,true,'detail-status'); }
  finally { state.busy = false; }
};
for (const kind of ['logo','video']) $("media-"+kind).onchange = async event => {
  const file = event.target.files[0], g = state.selected; if (!file || !g?.key || state.busy) return;
  if (file.size > 64*1024*1024) { report('Escolha um arquivo de até 64 MB.',true,'detail-status'); return; }
  state.busy = true; report('Importando mídia…',false,'detail-status');
  try {
    const csrf = await refreshCsrf(); // token atual, mesmo depois de o servidor reiniciar
    const response = await fetch('/api/tv/media?'+new URLSearchParams({key:g.key,kind}),{method:'POST',headers:{'X-PyRetro-CSRF':csrf,'Content-Type':'application/octet-stream'},body:file});
    const data = await response.json(); if (!response.ok) throw new Error(data.error || 'Falha na importação');
    invalidate();
    g.media = data; report('Mídia salva neste PC.',false,'detail-status');
    if (data.video) { $("detail-video").src = data.video; $("detail-video").hidden = false; }
    await refreshHomeAfterPlay();
  } catch(error) { report(error.message,true,'detail-status'); }
  finally { state.busy = false; event.target.value = ''; }
};
// Marca "tem port" (08/12/2026): só informa; o jogo continua no console. Grava como o progresso (cria o cartão da ROM se faltar).
function updatePortButton(g) { const on = !!g.tracking?.port; $("port-toggle").textContent = on ? "Tem port" : "Marcar port"; $("port-toggle").setAttribute("aria-pressed", String(on)); }
$("port-toggle").onclick = async () => {
  const g = state.selected; if (!g || state.busy) return;
  const campos = {port: !g.tracking?.port}; state.busy = true;
  try {
    await api(g.id ? "/api/library/edit" : "/api/library/track", g.id ? {id: g.id, campos} : {nome: g.name, code: g.code, plataforma: g.platform, fonte: `rom:${g.code}`, campos});
    g.tracking = {...(g.tracking || {}), ...campos}; updatePortButton(g); refreshBadges(g);
    report(campos.port ? "Marcado: tem port." : "Marca de port retirada.", false, "detail-status");
  } catch (e) { report(`Não foi salvo: ${e.message}`, true, "detail-status"); }
  finally { state.busy = false; }
};
$("close").onclick = backGame;
$("details").addEventListener("cancel", e => { e.preventDefault(); if (!closeFichaPanel()) backGame(); });
$("save").onclick = async () => {
  if (state.busy) return;
  const g = state.selected; const campos = {...state.draft}; state.busy = true;
  $("details").querySelectorAll("button").forEach(b => { b.disabled = true; });
  report("Salvando…", false, "detail-status");
  try {
    await api(g.id ? "/api/library/edit" : "/api/library/track", g.id ? {id: g.id, campos} : {nome: g.name, code: g.code, plataforma: g.platform, fonte: `rom:${g.code}`, campos});
    Object.assign(g.tracking, campos); render(); refreshBadges(g); report("Progresso salvo.", false, "detail-status");
  } catch (e) { report(`Não foi salvo: ${e.message}`, true, "detail-status"); }
  finally { state.busy = false; $("details").querySelectorAll("button").forEach(b => { b.disabled = b.dataset.unavailable === "true"; }); $("download").disabled = !!state.download; $("save").focus(); }
};
$("download").onclick = () => downloadGame(false);
// playAfter: true abre o emulador ao concluir; "port" abre o port do RecompLauncher (play.js registra o gancho).
export const afterDownload = {port: null};
export async function downloadGame(playAfter) {
  if (state.download || state.busy) return;
  const b = $("download"); const g = state.selected;
  if (!b.dataset.confirm) { showMoreMenu(); arm(b, "Confirmar download"); b.dataset.playAfter = String(playAfter); report(playAfter === "port" ? "Baixar a ROM e abrir o port ao concluir?" : playAfter ? "Baixar este jogo e abrir o emulador ao concluir?" : "Baixar este jogo do seu Drive para o PC?", false, "detail-status"); return; }
  playAfter = b.dataset.playAfter; disarm(b);
  b.disabled = true; state.download = g;
  report(`Baixando ${g.name}…`, false, "download-status");
  try {
    const {job} = await api("/api/heavy/download", {code: g.code, name: g.downloadName});
    const stream = new EventSource(`/api/fetch/stream?job=${encodeURIComponent(job)}`);
    let success = false, failure = "";
    function finish(message, error) { stream.close(); state.download = null; report(message, error, "download-status"); b.disabled = false; b.hidden = !state.selected?.downloadName; b.textContent = "⬇ Baixar para este PC"; if (state.selected === g) report(message, error, "detail-status"); }
    stream.onmessage = e => {
      const data = JSON.parse(e.data);
      if (data.type === "system_done") { success = data.result.ok; if (!success) failure = data.result.message || "falha no download"; }
      if (data.type === "error") failure = data.message || "falha no download";
      if (data.type === "job_done") {
        invalidate();
        if (success && !failure) { g.local = true; g.downloadName = null; render(); finish(`${g.name}: download concluído.`, false);
          if (state.selected === g && $("details").open) refreshPlayOptions(g);
          if (playAfter === "true") playDownloaded(g); else if (playAfter === "port") afterDownload.port?.(g); }
        else finish(`${g.name}: ${failure || "download não confirmado"}.`, true);
      }
    };
    stream.onerror = () => finish("A conexão com o download foi interrompida. Confira o resultado na coleção antes de tentar novamente.", true);
    if (state.selected === g) report("Download em andamento. Você pode voltar e navegar pelo acervo.", false, "detail-status");
  } catch (e) { state.download = null; b.disabled = false; b.textContent = "⬇ Baixar para este PC"; report(e.message, true, "download-status"); }
}
