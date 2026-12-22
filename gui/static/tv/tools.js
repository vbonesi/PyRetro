import {runJob} from "./api.js";
import {symbolBox} from "./icons.js";
import {load, render} from "./catalog.js";
import {destinationOf, markCurrent} from "./sidebar.js";
import {state} from "./state.js";
import {$, button, report} from "./dom.js";
import {pushOverlay, toolRoute} from "./router.js";
import {closePage, openPage} from "./pages.js";
import {toolAdicionar, toolRecomp} from "./tools-add.js";
import {toolCovers, toolLibrary, toolMaintenance, toolOrganize, toolTextures} from "./tools-library.js";
import {toolMemcards, toolPhoneSaves} from "./tools-saves.js";
import {toolCloudSaves} from "./tools-saves-painel.js";
import {toolDiagnostics, toolSaude, toolSettings, toolSetup} from "./tools-system.js";
// --- Ferramentas: o que antes só a interface completa fazia ------------------
let toolReturnFocus, toolRouted = false;
export function toolStatus(message, error = false) { report(message, error, "tool-status"); }
// `id` dá endereço à ferramenta (#/ferramentas/<id>); sem id (remover, decompor) ela não tem rota.
export function openTool(title, render, id) {
  toolReturnFocus = document.activeElement; toolRouted = !!id; if (id) pushOverlay(toolRoute(id)); $("tool-title").textContent = title;
  // Corpo novo a cada abertura: resposta atrasada da ferramenta anterior cai num elemento descartado.
  const body = Object.assign(document.createElement("div"), {id: "tool-body"}); $("tool-body").replaceWith(body);
  $("tool-log").hidden = true; $("tool-log").textContent = ""; toolStatus("");
  openPage($("tool-dialog")); $("tool-close").focus();
  Promise.resolve(render(body)).catch(e => toolStatus(e.message, true)).then(() => { if (document.activeElement === $("tool-close")) body.querySelector("button")?.focus(); });
}
export function closeTool() {
  const routed = toolRouted; hideTool();
  if (routed && /^#\/ferramentas\/./.test(location.hash)) history.back();
}
export function isToolRouted() { return toolRouted && $("tool-dialog").open; }
export function openToolById(id) {
  const tool = TOOLS.find(t => t[0] === id); if (!tool) return false;
  openTool(tool[2], tool[4], id); return true;
}
export function hideTool() { toolRouted = false; closePage($("tool-dialog")); markCurrent(destinationOf(state.kind)); (toolReturnFocus?.isConnected ? toolReturnFocus : $("destinations").querySelector("button"))?.focus(); }
$("tool-close").onclick = closeTool;
$("tool-dialog").addEventListener("cancel", e => { e.preventDefault(); closeTool(); });
export async function toolJob(url, body, done) {
  const log = $("tool-log"); log.hidden = false; log.textContent = "";
  toolStatus("Rodando…"); $("tool-status").scrollIntoView({block: "nearest"});
  try {
    const result = await runJob(url, body, data => {
      if (data.type === "log") { log.textContent += data.line + "\n"; log.scrollTop = log.scrollHeight; }
      if (data.type === "progress" && data.status) toolStatus(`${data.status}${data.total ? ` ${Math.floor(100 * data.feito / data.total)}%` : ""}…`);
    });
    toolStatus(result.message || (result.ok ? "Concluído." : "Terminou com erro; veja o registro."), !result.ok);
    if (done) await done(result);
    return result;
  } catch (e) { toolStatus(e.message, true); }
}
const TOOLS = [
  ["organizar", "folder", "Organizar ROMs novas", "Move o que chegou na pasta de organizar para o sistema certo", toolOrganize],
  ["memcards", "save", "Memory cards PS1/PS2", "Exportar, transferir, importar e apagar saves dos cards", toolMemcards],
  ["celular-psp", "phone", "Saves do celular (PSP)", "Baixa para o PC os saves do PPSSPP do celular, pelo cabo", toolPhoneSaves],
  ["nuvem", "cloud", "Saves", "Por jogo: PC, celular e nuvem, conflitos, versões anteriores e fixadas", toolCloudSaves],
  ["texturas", "brush", "Texturas HD", "Catálogo completo, no PC ou no celular, e importar arquivo ou link", toolTextures],
  ["recomp", "pad", "Ports do RecompLauncher", "Jogos com port de fã (pelo IGDB): marcar \"Tem port\" e conferir as dúvidas", toolRecomp],
  ["adicionar", "plus", "Adicionar jogo", "Nome, plataforma e situação: busca no IGDB e preenche capa, gênero, sinopse e onde roda", toolAdicionar],
  ["biblioteca", "books", "Biblioteca", "Atualizar Heroic, Steam e Switch, buscar capas e adicionar jogos", toolLibrary],
  ["capas", "image", "Capas dos sistemas", "Buscar capas que faltam nas ROMs leves e pesadas", toolCovers],
  ["manutencao", "wrench", "Manutenção", "Backup de configs, nomes de arquivo e playlists do RetroArch", toolMaintenance],
  ["configuracoes", "gear", "Configurações", "Pastas do PC e do celular usadas pelo PyRetro", toolSettings],
  ["saude", "check", "Saúde do acervo", "ROMs com suspeita de defeito, repetidas, sem cartão ou sem capa", toolSaude],
  ["diagnostico", "pulse", "Diagnóstico", "Confere pastas e programas; relatório sem dados privados", toolDiagnostics],
  ["primeiros-passos", "flag", "Primeiros passos", "Cria a configuração e as pastas que faltam e avisa o que o setup precisa instalar", toolSetup],
];
// "Mais" (plano de 07/12/2026): além das ferramentas, as telas que saíram da barra (Destaques, Apps e stream, Estatísticas).
const TELAS = [["home", "Destaques", "Jogando, favoritos, neste PC, recentes e mais jogados"], ["apps", "Apps e stream", "Moonlight, Steam Link, XBXPlay, Chiaki e outros apps"],
  ["stats", "Estatísticas", "Números da Biblioteca, por plataforma e por gênero"]];
export function renderTools() {
  const telas = TELAS.map(([kind, title, text]) => {
    const card = button("", () => load(kind)); card.className = "game system-card stat-card"; card.dataset.tela = kind;
    card.append(symbolBox({home: "home", apps: "tv", stats: "chart"}[kind]), Object.assign(document.createElement("strong"), {textContent: title}), Object.assign(document.createElement("small"), {textContent: text}));
    return card;
  });
  $("gallery").replaceChildren(...telas, ...TOOLS.map(([id, symbol, title, text, open]) => {
    const card = button("", () => openTool(title, open, id)); card.className = "game system-card stat-card";
    card.append(symbolBox(symbol),
      Object.assign(document.createElement("strong"), {textContent: title}), Object.assign(document.createElement("small"), {textContent: text}));
    return card;
  }));
  report("Ferramentas de organização e manutenção. Ações que mexem em arquivos pedem confirmação.");
}
