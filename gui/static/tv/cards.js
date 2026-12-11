import {$, button, nomePlataforma, report} from "./dom.js";
import {coverFrame} from "./cover-frame.js";
import {openContextMenu} from "./context.js";
import {openGame} from "./game.js";
import {findGameByKey} from "./catalog.js";
import {showSpotlight} from "./home.js";
import {showHero} from "./systemgrid.js";
import {RODA, badgeKey, cardGames, observedSaves, posseTexto, rodaOf, state} from "./state.js";
function gameBadges(g) {
  const t = g.tracking || {}, badges = [];
  if (t.platinado) badges.push(['Platinado', 'Jogo platinado']);
  else if (t.finalizado) badges.push(['✓ Finalizado', 'Jogo finalizado']);
  else if (t.iniciado) badges.push(['▶ Jogando', 'Jogo iniciado']);
  // Uma marca só (08/12/2026): o selo "Port" vem de tracking.port; o port do RecompLauncher só detalha a dica.
  if (t.port) badges.push(['Port', g.recomp ? `Port de fã no RecompLauncher: ${g.recomp.nome}${g.recomp.android ? ' · tem versão para o celular' : ''}${g.recomp.instalado ? ' (instalado)' : ''}` : 'Tem port (oficial ou de fã): procure no Recomp Launcher']);
  if (t.nota != null) badges.push([`${notaEspecial(t.nota) ? '✦' : '★'} ${String(t.nota).replace('.', ',')}`, notaEspecial(t.nota) ? 'Nota: jogo muito especial' : 'Nota', notaColor(t.nota)]);
  const minutes = Math.floor((g.playtime?.seconds || 0) / 60);
  if (minutes > 0) badges.push([minutes >= 60 ? `${Math.floor(minutes/60)}h${String(minutes%60).padStart(2,'0')}` : `${minutes}min`, 'Tempo registrado neste PC']);
  // Selos de plataforma (Switch, PS4, Xbox, PC, Switch 2); ✓ marca onde o Victor tem o jogo.
  const jogar = t.jogar || {}, tamanho = id => t.onde_roda?.[id]?.gb;
  for (const [id, label] of rodaOf(g)) {
    const mine = jogar.estado === "tenho" && jogar.plataforma === id;
    badges.push([`${mine ? "✓ " : ""}${label}`, `${mine ? "Você tem este jogo" : "Existe"} no ${label}${tamanho(id) ? ` (~${String(tamanho(id)).replace(".", ",")} GB)` : ""}${mine && id === "pc" && jogar.loja ? ` · ${jogar.loja}` : ""}`]);
  }
  // Onde tem e onde jogou sem ter: quando há mais de um lugar, quando jogou sem ter (Xbox 360, celular, emulação…) ou quando tem
  // fora das plataformas dos selos (comprado no celular).
  const foraDosSelos = (t.tenho_em || []).some(x => !RODA.some(([id]) => id === x.plataforma));
  if ((t.tenho_em || []).length > 1 || (t.joguei_em || []).length || foraDosSelos) badges.push([posseTexto(t), "Onde você tem e onde jogou este jogo"]);
  if (!rodaOf(g).length && jogar.estado === "quero") badges.push(["♡ Quero jogar", "Quero jogar; ainda sem plataforma conhecida"]);
  if (observedSaves.get(badgeKey(g))) badges.push(['Save no PC', 'Save encontrado neste PC na última consulta']);
  return badges;
}
export function fillBadges(target, g) {
  target.replaceChildren();
  for (const [label, title, color] of gameBadges(g)) {
    const badge = document.createElement('span'); badge.className = 'badge';
    if (color) { badge.style.color = color; badge.style.borderColor = color; }
    badge.textContent = label; badge.title = title; badge.setAttribute('aria-label', `${title}: ${label}`);
    target.append(badge);
  }
  target.hidden = !target.children.length;
}
export function refreshBadges(g) {
  for (const card of document.querySelectorAll('.game')) {
    const item = cardGames.get(card);
    if (item && badgeKey(item) === badgeKey(g)) fillBadges(card.querySelector('.badges'), g);
  }
  if (state.selected === g) fillBadges($('game-badges'), g);
}
// Cartão esboçado (fileira "Continuar" guardada neste aparelho): a ficha abre pelo jogo inteiro, achado pela chave.
async function inteiro(g) {
  if (!g.guardado) return g;
  const real = await findGameByKey(g.key).catch(() => null);
  if (!real) report("Este jogo não está mais no catálogo.", true);
  return real;
}
export function gameCard(g) {
    const card = button("", async () => { if (!g.guardado) return openGame(g, card); const real = await inteiro(g); if (real) openGame(real, card); }); card.className = "game";
    cardGames.set(card, g); card.dataset.key = g.key || (g.id ? `pc:${g.id}` : `${g.code}:${g.romName}`);
    card.addEventListener("focus", () => { if (state.kind === "home") showSpotlight(g); else if (state.kind === "system") showHero(g); });
    // Mouse: botão direito favorita, igual ao X do controle.
    // Mouse: botão direito (ou a tecla Menu do teclado) abre as opções do jogo; do teclado o evento vem sem coordenadas.
    card.addEventListener("contextmenu", e => {
      e.preventDefault(); card.focus();
      const box = card.getBoundingClientRect(), keyboard = !e.clientX && !e.clientY;
      const x = keyboard ? box.left + box.width / 2 : e.clientX, y = keyboard ? box.top + box.height / 2 : e.clientY;
      if (g.guardado) inteiro(g).then(real => { if (real) openContextMenu(real, card, x, y); }); else openContextMenu(g, card, x, y);
    });
    if (g.cover) card.append(coverFrame(g.cover));
    else { const art = document.createElement("div"); art.className = "art placeholder"; art.textContent = "✦"; card.append(art); }
    const title = document.createElement("strong"); title.textContent = (g.favorite ? "★ " : "") + g.name;
    const meta = document.createElement("small");
    meta.textContent = [nomePlataforma(g.platform, g.code), g.downloadName && !g.local ? "No Drive" : g.local ? "Neste PC" : ""].filter(Boolean).join(" · ");
    if (g.platform) meta.prepend(plataformaIcone(plataformaInfo(g.code, g.platform)));
    const badges = document.createElement('span'); badges.className = 'badges'; fillBadges(badges, g);
    card.append(title, meta, badges); return card;
}
