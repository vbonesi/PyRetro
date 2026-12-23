import {$} from "./dom.js";
export const state = {sistemas: null, continuar: null, nestePc: null, sistemaInfo: null, query: "", installedOnly: false, f: {onde: [], situacao: [], genero: [], quem: []}, sortear: null, kind: "systems", code: "", quick: "all", order: "", system: "", filter: "", items: [], systems: [], light: [], request: 0, selected: null, draft: null, busy: false, download: null, preferences: {favorites: [], theme: "dark"}, home: null};
export const collections = [["systems", "Sistemas"], ["system", "Sistema"], ["home", "Destaques"], ["library", "Biblioteca"], ["wishlist", "Desejados"], ["apps", "Apps e stream"], ["tools", "Ferramentas"], ["stats", "Estatísticas"], ["draw", "Sortear"]];
export const cardGames = new WeakMap();
export const observedSaves = new Map();
export const badgeKey = g => g.key || (g.code ? `${g.code}:${g.romName}` : `pc:${g.id}`);
export const WISHLIST_STORES = {steam: "Steam", psn: "PS4", xbox: "Xbox", switch: "Switch", switch2: "Switch 2"};
// Texturas no PC: pacotes do catálogo deste sistema com nome parecido; instalar baixa e
// extrai como na web (/api/texturas/instalar). Importar arquivo ou link continua na web.
export const TEXTURE_SYSTEMS = {PS2: "PS2", PSP: "PSP"};
// Plataformas do Victor na ordem de prioridade do card (core/onde_roda.py): Switch e PS4 primeiro.
export const RODA = [["switch", "Switch"], ["ps4", "PS4"], ["xbox", "Xbox"], ["pc", "PC"], ["switch2", "Switch 2"]];
export const rodaOf = g => RODA.filter(([id]) => g.tracking?.onde_roda?.[id]?.existe === true);
// Valor do filtro "Onde roda": "" (qualquer), "quero" (quero jogar) ou o id de uma plataforma.
// Console retrô individual (S2): código -> rótulo; `g.consoles` vem do servidor (core/consoles.py) e inclui as entradas das coleções.
// Sistemas PS1, PS2 e PSP no filtro "Onde jogar" (06/12/2026); `g.consoles` do servidor já os traz (core/consoles.SISTEMAS).
export const SISTEMAS_CONSOLES = [["PS", "PS1"], ["PS2", "PS2"], ["PSP", "PSP"]];
export const RETRO_CONSOLES = [["ARCADE", "Arcade"], ["FC", "NES"], ["SFC", "SNES"], ["MD", "Mega Drive"], ["SMS", "Master System"], ["GG", "Game Gear"],
  ["GB", "Game Boy"], ["GBC", "Game Boy Color"], ["GBA", "Game Boy Advance"], ["N64", "Nintendo 64"], ["PCE", "PC Engine"], ["PCECD", "PC Engine CD"]];
export const rodaMatch = (g, value) => !value || (value === "quero" ? g.tracking?.jogar?.estado === "quero"
  : value.startsWith("retro:") ? (g.consoles || []).includes(value.slice(6)) || g.code === value.slice(6)
  : g.tracking?.onde_roda?.[value]?.existe === true || (g.consoles || []).includes(value));
export const ui = {spotlightGame: undefined, emulatorRunning: false};

// Coleção ou versão (ex.: Advance Wars 1+2 Re-Boot Camp): cada entrada com ROM retrô aponta ao jogo jogável do mesmo sistema,
// que já oferece baixar e jogar como qualquer ficha de ROM (casa pelo título, nunca o próprio card).
export const RETRO_CODES = ["FC", "SFC", "MD", "SMS", "GG", "GB", "GBC", "GBA", "N64", "PCE", "PCECD", "ARCADE"];
const tituloChave = s => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
export const edicoesRetro = g => (g.tracking?.edicoes || []).filter(e => RETRO_CODES.includes(String(e.rom || "").replace(/^rom:/, "")));
export function jogoDaEdicao(items, card, e) {
  const code = String(e.rom || "").replace(/^rom:/, ""), alvo = tituloChave(e.nome);
  return items.find(x => x !== card && x.code === code && tituloChave(x.name) === alvo) || null;
}
// Jogos de dentro de coleções (core/colecao.py): cada entrada com nota vira um item de ranking "Nome (Coleção)".
// Abrir um deles abre a ficha da coleção (`parent`).
export const itensDeColecao = items => items.flatMap(g => g.tracking?.tipo_card !== "colecao" ? [] : (g.tracking.edicoes || [])
  .filter(e => e.tipo === "item" && e.progresso?.nota != null)
  .map(e => ({key: `${g.key || g.id}#${e.nome}`, name: `${e.nome} (${g.name})`, platform: g.platform, code: g.code, cover: g.cover, local: false, parent: g,
    tracking: {nota: e.progresso.nota, iniciado: e.progresso.iniciado, finalizado: e.progresso.finalizado, platinado: e.progresso.platinado, genero: g.tracking.genero}})));
// "Joguei em…" sem ter o jogo ali: rótulo "Xbox Series S (Game Pass)", "Celular (grátis)", "SNES (emulação)". Mesmos rótulos e vias de
// core/onde_roda.py (rotulo_plataforma, VIAS_ROTULO) e do OndeRoda.kt; casos em tests/fixtures/sistemas_casos.json. Valor desconhecido = o código.
export const VIAS_JOGUEI = {emprestimo: "empréstimo", assinatura: "assinatura", demo: "demo", pirata: "pirata", gratis: "grátis", emulacao: "emulação"};
const ROTULO_PLATAFORMA = Object.fromEntries([["switch", "Switch"], ["ps4", "PS4"], ["xbox", "Xbox Series S"], ["pc", "PC"], ["switch2", "Switch 2"],
  ["xbox360", "Xbox 360"], ["celular", "Celular"], ...SISTEMAS_CONSOLES, ...RETRO_CONSOLES]);
export const rotuloJoguei = e => { const base = e.plataforma === "pc" && e.loja ? e.loja : (ROTULO_PLATAFORMA[e.plataforma] || e.plataforma); const d = e.servico || VIAS_JOGUEI[e.via]; return d ? `${base} (${d})` : base; };
export const posseTexto = t => [(t?.tenho_em || []).length ? `Tenho: ${t.tenho_em.map(x => x.rotulo).join(" · ")}` : "", (t?.joguei_em || []).length ? `Joguei: ${t.joguei_em.map(rotuloJoguei).join(" · ")}` : ""].filter(Boolean).join(" · ");
