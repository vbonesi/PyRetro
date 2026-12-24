/* Ferramentas do app: diagnóstico, primeiros passos e configurações. */
import {api, invalidate} from "./api.js";
import {$, actions, button, confirmButton, heading, hint, row} from "./dom.js";
import {openTextEntry} from "./search.js";
import {state} from "./state.js";
import {toolJob, toolStatus} from "./tools.js";
// Relatório do Codex (core/diagnostics.py): só presença de pastas e programas, sem caminhos.
const NOMES_DIAG = {roms: "Pasta de ROMs", saves: "Pasta de saves", states: "Pasta de estados", backups: "Pasta de backups", rclone: "rclone", "bonisarch-emulator": "Lançador de emuladores", "7z": "7z (compactados)"};
// Nuvem (chave `cloud` de /api/diagnostics): segmento do diário e manifesto de saves que não deram para ler. Enquanto houver,
// as mudanças daquele aparelho não chegam, ou baixar e esquecer saves ficam bloqueados; o servidor não manda caminho nem erro.
// Problema: true = ✗, false = ✓, null = ? (ainda não conferido: não dá para dizer "sem problema"; revisão r3, B5).
const NAO_CONFERIDO = "ainda não conferido desde que o serviço subiu";
const quando = t => {
  if (t == null) return NAO_CONFERIDO;
  const d = new Date(t * 1000), hora = d.toLocaleTimeString("pt-BR", {hour: "2-digit", minute: "2-digit"});
  return d.toDateString() === new Date().toDateString() ? `conferido às ${hora}` : `conferido em ${d.toLocaleDateString("pt-BR", {day: "2-digit", month: "2-digit"})} às ${hora}`;
};
const situacao = (ilegiveis, t) => ilegiveis ? [`com problema (${quando(t)})`, true] : t == null ? [NAO_CONFERIDO, null] : [`sem problema (${quando(t)})`, false];
export const iconeDiagnostico = problema => problema == null ? "?" : problema ? "✗" : "✓";
export function linhasNuvem(cloud) {
  if (!cloud?.enabled) return [];
  const diario = cloud.journal || {}, saves = cloud.saves || {}, linhas = [];
  linhas.push(["Diário da Biblioteca", ...(diario.ok === false ? [`a última rotina falhou (${quando(diario.checked_at)}); veja o log do serviço`, true] : situacao((diario.unreadable || []).length > 0, diario.checked_at))]);
  for (const u of diario.unreadable || []) linhas.push([`Diário do ${u.device} ilegível na nuvem (${u.segment})`, "as mudanças dele não chegam até ser corrigido.", true]);
  linhas.push(["Saves na nuvem", ...situacao((saves.unreadable || []).length > 0, saves.checked_at)]);
  for (const u of saves.unreadable || []) linhas.push([`Manifesto de saves do ${u.device} ilegível (${u.group})`, "baixar e esquecer ficam bloqueados até ele ser lido.", true]);
  return linhas;
}
export async function toolDiagnostics(body) {
  body.replaceChildren(hint("Conferindo…"));
  const [r, registro] = await Promise.all([api("/api/diagnostics"), api("/api/falhas").catch(() => ({falhas: []}))]);
  const icon = {present: "✓", missing: "✗", unavailable: "?"};
  const outros = document.createElement("div"); outros.append(heading("Falhas nos outros aparelhos"), hint("Lendo a nuvem…"));
  body.replaceChildren(
    ...r.checks.map(c => row(`${icon[c.status] || "?"} ${NOMES_DIAG[c.id] || c.id}${c.action ? ` · ${c.action}` : ""}`)),
    ...linhasNuvem(r.cloud).map(([titulo, detalhe, problema]) => Object.assign(row(`${iconeDiagnostico(problema)} ${titulo} · ${detalhe}`), {className: problema ? "save-row error" : "save-row"})),
    hint(`Jogo aberto pelo PyRetro: ${{idle: "nenhum", running: "sim", starting: "abrindo", error: "erro na última sessão"}[r.play_state] || "desconhecido"}.`),
    ...r.limits.map(hint), hint(r.privacy),
    actions(button("Atualizar", () => toolDiagnostics(body))),
    heading("Falhas registradas"),
    ...(registro.falhas.length ? registro.falhas.map(linha => row(linha)) : [hint("Nenhuma falha registrada neste PC.")]),
    outros,
    // A página /diagnostics não tem suporte a controle (na janela nativa é um beco sem saída): o link some no modo controle.
    Object.assign(document.createElement("p"), {className: "hint diag-link", innerHTML: 'Versão para copiar e enviar: <a href="/diagnostics">/diagnostics</a>.'}));
  // Vem da nuvem e demora: chega depois, sem segurar o resto da tela.
  const {aparelhos, erro} = await api("/api/falhas/aparelhos").catch(e => ({erro: e.message}));
  outros.replaceChildren(...(aparelhos?.length ? aparelhos.flatMap(a => [heading(`Falhas registradas · ${a.nome}`),
    ...(a.falhas.length ? a.falhas.map(linha => row(linha)) : [hint("Nenhuma.")])])
    : [heading("Falhas nos outros aparelhos"), hint(erro || "Nenhum outro aparelho publicou falhas.")]));
}
// Saúde do acervo (core/saude.py): só mostra; nada aqui apaga ou renomeia. "Não reconhecida" é neutro: quase sempre é tradução.
const LIMITE_SAUDE = 60;
export async function toolSaude(body) {
  body.replaceChildren(hint("Carregando…"));
  const r = await api("/api/saude");
  const quando = r.quando ? new Date(r.quando * 1000).toLocaleString("pt-BR", {dateStyle: "short", timeStyle: "short"}) : null;
  const linhas = r.sistemas.map(s => row(`${s.problemas ? "✗" : "✓"} ${s.code} · ${s.total} ROMs · ${s.original} originais · ${s.variante} traduções ou modificadas · ${s.total - s.original - s.variante} não reconhecidas`));
  body.replaceChildren(
    hint(quando ? `ROMs e discos conferidos em ${quando}.` : "As ROMs ainda não foram conferidas. A primeira vez leva alguns minutos; as seguintes só olham o que mudou."),
    actions(button(quando ? "Conferir de novo" : "Conferir ROMs", () => toolJob("/api/saude", {}, () => toolSaude(body)))),
    ...linhas,
    ...(quando ? [hint("“Não reconhecida” não é defeito: as listas públicas não têm a maioria das traduções de fã nem jogo modificado.")] : []),
    ...(r.ilegiveis ? [hint(`${r.ilegiveis} ROM(s) não puderam ser lidas agora; confira de novo.`)] : []),
    ...r.secoes.flatMap(s => [heading(`${s.titulo} (${s.itens.length})`),
      ...(s.itens.length && s.fazer ? [hint(s.fazer)] : []),
      ...(s.itens.length ? s.itens.slice(0, LIMITE_SAUDE).map(i => row(`${i.code} · ${i.nome}${i.detalhe ? ` · ${i.detalhe}` : ""}`)) : [hint("Nenhuma.")]),
      ...(s.itens.length > LIMITE_SAUDE ? [hint(`E mais ${s.itens.length - LIMITE_SAUDE}.`)] : [])]));
}
// Assistente de primeira execução (core/firstrun.py): só cria configuração e pastas vazias; programas são do setup.
export async function toolSetup(body) {
  body.replaceChildren(hint("Conferindo…"));
  const r = await api("/api/setup/status");
  const icon = {ok: "✓", missing: "✗", optional: "○"};
  const fixable = r.steps.some(step => step.fixable);
  body.replaceChildren(
    hint(r.ready ? "Tudo no lugar para usar o PyRetro." : "Falta preparar o PyRetro neste computador."),
    ...r.steps.flatMap(step => [row(`${icon[step.state] || "?"} ${step.label}`), ...(step.detail ? [hint(step.detail)] : [])]),
    actions(...(fixable ? [button("Criar o que falta", async () => {
        // Grava em disco: POST com o token (revisão #14 / 2.2).
        try { const done = await api("/api/setup/apply", {}); invalidate(); toolStatus(done.created.length ? `Criado: ${done.created.join(", ")}.` : "Nada a criar."); await toolSetup(body); }
        catch (e) { toolStatus(e.message, true); }
      })] : []),
      button("Verificar de novo", () => toolSetup(body)),
      ...(r.ready && !state.systems?.length ? [button("Abrir o acervo", () => location.reload())] : [])),
    hint("O PyRetro não instala programas nem apaga arquivos: emuladores, rclone e o lançador vêm do setup do sistema."));
}
// Nome de tela para cada chave de config.toml; chave sem nome aqui aparece como está.
const CAMPOS = {roms_root: "ROMs", capas_root: "Capas", saves_root: "Saves", states_root: "Save states", runtime_logs_root: "Registros dos emuladores",
  backups_root: "Backups", retroarch_root: "RetroArch", retroarch_cfg_path: "Arquivo de configuração do RetroArch",
  organizar_dir: "Entrada do Organizar", library_root: "Biblioteca", nsw_root: "Jogos de Switch", device_serial: "Número de série do aparelho",
  jogos_root: "Pasta de jogos", thumbnails_root: "Miniaturas"};
export async function toolSettings(body) {
  const cfg = await api("/api/settings"), changed = {pc: {}, android: {}};
  const draw = () => body.replaceChildren(hint("Pastas usadas pelo PyRetro. Só os campos alterados mudam ao salvar."),
    ...["pc", "android"].flatMap(section => [heading(section === "pc" ? "PC" : "Android"), ...Object.entries(cfg[section] || {}).map(([key, value]) => {
      const now = changed[section][key] ?? value;
      const nome = CAMPOS[key] || key;
      return button(`${key in changed[section] ? "• " : ""}${nome}: ${now}`, () => openTextEntry(nome, now, v => { if (v !== value) changed[section][key] = v; else delete changed[section][key]; draw(); }));
    })]),
    actions(confirmButton("Salvar", "Confirmar: salvar", async () => {
      try { await api("/api/settings", {pc: {...cfg.pc, ...changed.pc}, android: {...cfg.android, ...changed.android}}); toolStatus("Configurações salvas."); Object.assign(cfg.pc, changed.pc); Object.assign(cfg.android, changed.android); changed.pc = {}; changed.android = {}; draw(); }
      catch (e) { toolStatus(e.message, true); }
    })));
  draw();
}
