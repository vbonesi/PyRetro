import {api, invalidate} from "./api.js";
import {launchApp} from "./catalog-views.js";
import {conferirContinuar, render} from "./catalog.js";
import {$, button, disarm, formatTime, markArmed, report} from "./dom.js";
import {downloadGame, afterDownload} from "./game.js";
import {setGameIndicator} from "./sidebar.js";
import {state, ui} from "./state.js";
let playRequest = 0, sessionTimer, sessionGame, launchedAt = 0, openName = "";
// Opções de jogo de um item; um jogo multidisco (g.discs) junta as opções de todos os discos que estão no PC.
async function playOptions(g) {
  const ask = name => api(`/api/play/options?code=${encodeURIComponent(g.code)}&name=${encodeURIComponent(name)}`);
  if (!g.discs?.length) return ask(g.romName);
  const answers = await Promise.all(g.discs.map(d => ask(d.romName).catch(() => ({options: []}))));
  return {...answers[0], options: answers.flatMap(a => a.options || [])};
}
export async function refreshPlayOptions(g) {
  const request = ++playRequest;
  const box = $("play-actions"); box.replaceChildren();
  $("play-hint").textContent = g.code ? "Conferindo arquivos para jogar…" : g.id ? (ehCardDePc(g) ? "Conferindo se está instalado na Steam/Heroic…" : "Conferindo…") : "";
  if (!g.code) return g.id ? refreshPcOption(g, request).then(() => portButton(g, request)) : undefined;
  try {
    const data = await playOptions(g);
    if (request !== playRequest || state.selected !== g) return;
    if (!data.launcher) throw new Error("O lançador bonisarch-emulator precisa estar instalado.");
    const options = data.options || [];
    try { g.emulator = localStorage.getItem(`pyretro-emulator:${g.code}:${g.romName}`) || ""; } catch (_) { g.emulator = g.emulator || ""; }
    if (!data.emulators?.some(e => e.id === g.emulator)) g.emulator = "";
    if (data.emulators?.length > 1) {
      for (const emulator of data.emulators) box.append(button(emulator.name, () => {
        g.emulator = emulator.id;
        try { localStorage.setItem(`pyretro-emulator:${g.code}:${g.romName}`, emulator.id); } catch (_) {}
        refreshPlayOptions(g);
      }, g.emulator === emulator.id));
    }
    for (const option of options) {
      const b = button(options.length === 1 ? "▶ Jogar neste PC" : `▶ Jogar: ${option.name}`, () => startGame(g, option.name));
      b.disabled = !!option.error; b.dataset.unavailable = String(!!option.error); box.append(b);
    }
    const broken = options.filter(o => o.error);
    $("play-hint").textContent = broken.length ? broken.map(o => `${o.name}: ${o.error}`).join(" · ") : options.length > 1 ? "Escolha o disco ou formato." : options.length ? "" : "A ROM precisa estar completa no PC para abrir o emulador.";
    if ((broken.length || !options.length) && g.driveName) {
      g.downloadName = g.driveName;
      $("download").hidden = false; $("download").disabled = !!state.download;
      $("download").textContent = g.local ? "⬇ Completar download" : "⬇ Baixar para este PC";
      box.append(button("⬇ Baixar e jogar", () => { disarm($("download")); downloadGame(true); $("download").focus(); }));
    }
    if ($("details").open && [document.body, $("close")].includes(document.activeElement)) {
      const play = [...box.querySelectorAll("button:not(:disabled)")].find(b => !b.hasAttribute("aria-pressed"));
      play?.classList.add("primary"); play?.focus();
    }
  } catch (e) { if (request === playRequest && state.selected === g) $("play-hint").textContent = e.message; }
  portButton(g, request);
}
// RL3 (08/12/2026): port de fã do RecompLauncher ao lado do Jogar. Instalado, abre o port (`--play`); senão, abre o
// RecompLauncher para instalar (sem link para a página do port: o nome vai na mensagem). A ROM tem de estar no PC.
function portButton(g, request) {
  if (request !== playRequest || state.selected !== g || !g.recomp) return;
  const p = g.recomp, box = $("play-actions");
  const botao = button(p.instalado ? "▶ Jogar o port" : "Instalar no RecompLauncher", () => playPort(g, p.instalado));
  box.append(botao);
  // Sem outra forma de jogar aqui, o port é a ação principal e recebe o foco.
  if (!box.querySelector(".primary")) {
    botao.classList.add("primary");
    if ($("details").open && [document.body, $("close")].includes(document.activeElement)) botao.focus();
  }
  if (!p.instalado) return;
  // Sem tempo neste PC, a frase "ainda sem tempo" contradiria o tempo do port: fica só o do port.
  if (p.segundos) $("game-time").textContent = [g.playtime?.seconds ? $("game-time").textContent : "", `No port (RecompLauncher): ${formatTime(p.segundos)}.`].filter(Boolean).join(" ");
}
async function playPort(g, instalado) {
  if (state.busy) return;
  // A ROM precisa estar inteira no PC: o RecompLauncher só enxerga as ROMs baixadas (pastas do PyRetro).
  // Sem a ROM, baixa do Drive (pede confirmação como o "Baixar e jogar") e abre o port ao concluir.
  if (instalado && g.code && !g.local) {
    if (!g.driveName) return report("A ROM não está no Drive: copie-a para este PC antes de jogar o port.", true, "detail-status");
    g.downloadName = g.driveName; $("download").hidden = false; disarm($("download"));
    afterDownload.port = d => playPort(d, true);  // registrado aqui: no carregamento, game.js ainda não terminou (import circular)
    downloadGame("port"); $("download").focus(); return;
  }
  state.busy = true;
  try {
    await api("/api/recomp/jogar", instalado ? {id: g.id} : {});
    report(instalado ? `Abrindo ${g.recomp.nome} pelo RecompLauncher…` : `RecompLauncher aberto: procure "${g.recomp.nome}" e instale.`, false, "detail-status");
  } catch (e) { report(`Não foi possível abrir: ${e.message}`, true, "detail-status"); }
  finally { state.busy = false; }
}
// Mensagem de um card sem jogo instalável: só card de PC fala de Steam/Heroic; console diz onde jogar.
export const ehCardDePc = g => /^(Steam|Epic Games Store|GOG|Amazon Games)$/.test(g.platform || "") || (g.tracking?.fontes || []).some(f => f === "steam" || f.startsWith("heroic:"));
export function pcHint(g) {
  if (ehCardDePc(g)) return "Não instalado na Steam/Heroic deste PC; abra pela loja para jogar.";
  const console = /switch 2/i.test(g.platform) ? "Switch 2" : /switch/i.test(g.platform) ? "Switch" : /playstation|ps4/i.test(g.platform) ? "PS4" : /xbox/i.test(g.platform) ? "Xbox" : "";
  if (!console) return "";
  // Jogo que ainda é só desejo não se joga: diz onde existe.
  const desejo = g.tracking?.jogar?.estado === "quero" && !g.tracking?.tenho_em?.length;
  return desejo ? `Existe no ${console}; ainda não é seu.` : `Jogue no ${console}.`;
}
async function refreshPcOption(g, request) {
  try {
    const data = await api(`/api/pc/options?id=${encodeURIComponent(g.id)}`);
    if (request !== playRequest || state.selected !== g) return;
    const box = $("play-actions");
    if (data.remote || data.store_app) {
      const remote = data.remote || data.store_app;
      box.append(button(remote.label, () => launchApp(remote.app, "detail-status")));
      $("play-hint").textContent = remote.hint;
      box.querySelector("button")?.classList.add("primary");
      if ($("details").open && [document.body, $("close")].includes(document.activeElement)) box.querySelector("button")?.focus();
    } else if (data.available) {
      box.append(button(`▶ Jogar neste PC · ${data.store === "steam" ? "Steam" : "Heroic"}`, () => startPcGame(g)));
      $("play-hint").textContent = "Abre pela loja instalada neste PC; depois registre o progresso aqui.";
      box.querySelector("button")?.classList.add("primary");
      if ($("details").open && [document.body, $("close")].includes(document.activeElement)) box.querySelector("button")?.focus();
    } else $("play-hint").textContent = pcHint(g);
  } catch (e) { if (request === playRequest && state.selected === g) $("play-hint").textContent = e.message; }
}
async function startPcGame(g) {
  if (state.busy) return;
  state.busy = true;
  try {
    await api("/api/pc/launch", {id: g.id});
    await refreshHomeAfterPlay();
    report(`${g.name} foi aberto pela loja. Ao terminar, volte aqui para registrar progresso e nota.`, false, "play-status");
    report("Pedido enviado à loja. A janela do jogo pode demorar a aparecer.", false, "detail-status");
  } catch (e) { report(`Não foi possível abrir: ${e.message}`, true, "play-status"); report(e.message, true, "detail-status"); }
  finally { state.busy = false; }
}
async function startGame(g, name) {
  if (state.busy) return;
  state.busy = true;
  // Retorno imediato ao A: o emulador pode levar alguns segundos para mostrar a janela.
  const waiting = `Abrindo ${g.name}…`;
  report(waiting, false, "play-status"); if (state.selected === g) report(waiting, false, "detail-status");
  try {
    const session = await api("/api/play/start", {code: g.code, name, ...(g.emulator ? {emulator: g.emulator} : {})});
    sessionGame = g; launchedAt = Date.now(); report(`Em jogo: ${g.name}. Ao sair, volte aqui para registrar progresso e nota.`, false, "play-status");
    if (state.selected === g) report("Emulador iniciado. Sair dele encerra a sessão; finalizar o jogo é uma escolha sua.", false, "detail-status");
    watchSession(session);
    refreshHomeAfterPlay();
  } catch (e) { report(`Não foi possível jogar: ${e.message}`, true, "play-status"); }
  finally { state.busy = false; }
}
export async function refreshHomeAfterPlay() {
  // Sistemas: o "Continuar" muda com a sessão que acabou de começar ou terminar.
  if (state.kind === "systems") conferirContinuar();
  if (!state.home) return;
  try {
    state.home = await api("/api/tv/home");
    const selected = state.selected;
    if (selected && $("details").open) {
      const fresh = Object.values(state.home).filter(Array.isArray).flat().find(g => g.key === selected.key);
      if (fresh?.playtime) { selected.playtime = fresh.playtime; $("game-time").textContent = `${formatTime(fresh.playtime.seconds)} em ${fresh.playtime.sessions} sessão(ões) registrada(s).`; }
    }
    if (state.kind === "home") render();
  } catch (_) { /* O próximo Atualizar relê os recentes, sem afetar o lançamento. */ }
}
export async function playDownloaded(g) {
  try {
    const data = await api(`/api/play/options?code=${encodeURIComponent(g.code)}&name=${encodeURIComponent(g.romName)}`);
    const valid = data.options.filter(o => !o.error);
    if (valid.length !== 1) {
      report(valid.length ? `${g.name}: download concluído. Escolha o disco/formato em Jogar.` : `${g.name}: download concluído, mas os arquivos ainda não estão prontos para jogar.`, !valid.length, "play-status");
      return;
    }
    await startGame(g, valid[0].name);
  } catch (e) { report(e.message, true, "play-status"); }
}
export function watchSession(session) {
  clearTimeout(sessionTimer);
  // Jogo aberto pelo PyRetro (sessão) ou emulador aberto pela tela de Apps: os dois contam como "em jogo".
  const apps = session.apps || [], playing = session.status === "running";
  ui.emulatorRunning = playing || apps.length > 0;
  openName = playing ? (sessionGame?.name || session.name || "") : (apps[0]?.name || "");
  setGameIndicator(ui.emulatorRunning ? openName || "emulador" : null, openGameDialog);
  if (playing) {
    if (!sessionGame) report(`Em jogo: ${session.name}`, false, "play-status");
  } else if (session.status === "finished" || session.status === "error") {
    const error = session.status === "error";
    report(error ? `O emulador encerrou com erro (${session.returncode}). Consulte o log do serviço.` : "Sessão encerrada. Você pode marcar o progresso e dar uma nota.", error, "play-status");
    if (sessionGame && state.selected === sessionGame && $("details").open) {
      report(error ? "O emulador encerrou com erro." : "Como foi a sessão? Registre o progresso e a nota.", error, "detail-status");
      $("progress-fields").hidden = false; $("progress-toggle").setAttribute("aria-expanded", "true");
      $("tracking").querySelector("button")?.focus();
    }
    sessionGame = null;
    invalidate();  // o servidor grava o tempo ao fim da sessão
    if (session.timeError) report(`Sessão encerrada, mas o tempo não foi salvo: ${session.timeError}`,true,'play-status');
    refreshHomeAfterPlay();
  } else if (session.status === "idle" && sessionGame) { sessionGame = null; report("", false, "play-status"); }  // o servidor reiniciou e esqueceu a sessão
  if (ui.emulatorRunning) followSession(2000);
  else if ($("game-dialog").open) closeGameDialog();
}
// Servidor reiniciando ou rede caindo: avisa e continua tentando, senão o "Em jogo" ficaria preso.
function followSession(delay) {
  clearTimeout(sessionTimer);
  sessionTimer = setTimeout(async () => {
    try { watchSession(await api("/api/play/status")); }
    catch (e) { report(`Não foi possível acompanhar o emulador: ${e.message}. Tentando de novo…`, true, "play-status"); followSession(5000); }
  }, delay);
}

// --- Jogo aberto: voltar ao emulador ou encerrá-lo pelo controle ---
// Antes, com o emulador aberto o PyRetro ignorava o controle por completo e não havia como fechar o jogo
// por aqui (só pelo menu do emulador, que o controle nem sempre alcança).
let stopArmed = false;
const resetStop = () => { stopArmed = false; disarm($("game-stop")); $("game-stop").textContent = "Encerrar jogo"; };
$("game-stop").addEventListener("blur", () => { if (stopArmed) { resetStop(); $("game-dialog-status").textContent = ""; } });
export function openGameDialog() {
  if (!ui.emulatorRunning || $("game-dialog").open) return;
  resetStop(); $("game-dialog-status").textContent = ""; $("game-dialog-status").classList.remove("error");
  $("game-dialog-name").textContent = openName ? `Em jogo: ${openName}` : "Emulador aberto";
  for (const id of ["game-back", "game-stop", "game-stay"]) $(id).disabled = false;
  $("game-dialog").showModal(); $("game-back").focus();
}
export function closeGameDialog() { if ($("game-dialog").open) $("game-dialog").close(); resetStop(); }
$("game-dialog").addEventListener("close", resetStop);
$("game-stay").onclick = closeGameDialog;
$("game-back").onclick = async () => {
  closeGameDialog();
  try { await api("/api/play/focus", {}); } catch (e) { report(`Não foi possível voltar ao jogo: ${e.message}`, true, "play-status"); }
};
$("game-stop").onclick = async () => {
  const status = $("game-dialog-status");
  if (!stopArmed) { stopArmed = true; markArmed($("game-stop")); $("game-stop").textContent = "Encerrar mesmo? Aperte A de novo"; status.textContent = "O que não foi salvo dentro do jogo se perde."; return; }
  disarm($("game-stop")); for (const id of ["game-back", "game-stop", "game-stay"]) $(id).disabled = true;
  status.classList.remove("error"); status.textContent = "Fechando o emulador…";
  try {
    watchSession(await api("/api/play/stop", {}));
    closeGameDialog(); report("Jogo encerrado.", false, "play-status");
  } catch (e) {
    status.classList.add("error"); status.textContent = `Não foi possível encerrar: ${e.message}`;
    for (const id of ["game-back", "game-stop", "game-stay"]) $(id).disabled = false; resetStop();
    api("/api/play/status").then(watchSession).catch(() => {});
  }
};
// Voltar ao PyRetro com o jogo ainda aberto (botão Guide/Home): oferece voltar ou encerrar. Logo depois de
// abrir o jogo a janela ainda não perdeu o foco, então o aviso não aparece nesses primeiros segundos.
window.addEventListener("focus", () => { if (ui.emulatorRunning && Date.now() - launchedAt > 8000) openGameDialog(); });
