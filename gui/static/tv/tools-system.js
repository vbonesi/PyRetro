/* Ferramentas do app: diagnóstico, primeiros passos e configurações. */
import {api, invalidate} from "./api.js";
import {$, actions, button, confirmButton, heading, hint, row} from "./dom.js";
import {openTextEntry} from "./search.js";
import {state} from "./state.js";
import {toolStatus} from "./tools.js";
// Relatório do Codex (core/diagnostics.py): só presença de pastas e programas, sem caminhos.
const NOMES_DIAG = {roms: "Pasta de ROMs", saves: "Pasta de saves", states: "Pasta de estados", backups: "Pasta de backups", rclone: "rclone", "bonisarch-emulator": "Lançador de emuladores"};
export async function toolDiagnostics(body) {
  body.replaceChildren(hint("Conferindo…"));
  const r = await api("/api/diagnostics");
  const icon = {present: "✓", missing: "✗", unavailable: "?"};
  body.replaceChildren(
    ...r.checks.map(c => row(`${icon[c.status] || "?"} ${NOMES_DIAG[c.id] || c.id}${c.action ? ` · ${c.action}` : ""}`)),
    hint(`Jogo aberto pelo PyRetro: ${{idle: "nenhum", running: "sim", starting: "abrindo", error: "erro na última sessão"}[r.play_state] || "desconhecido"}.`),
    ...r.limits.map(hint), hint(r.privacy),
    actions(button("Atualizar", () => toolDiagnostics(body))),
    // A página /diagnostics não tem suporte a controle (na janela nativa é um beco sem saída): o link some no modo controle.
    Object.assign(document.createElement("p"), {className: "hint diag-link", innerHTML: 'Versão para copiar e enviar: <a href="/diagnostics">/diagnostics</a>.'}));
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
  backups_root: "Backups", retroarch_root: "RetroArch", retroarch_cfg_path: "Arquivo de configuração do RetroArch", dolphin_data_root: "Dados do Dolphin",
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
