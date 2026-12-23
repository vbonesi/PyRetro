/* Grade de um sistema (R3 do plano de 07/12/2026): capa do jogo em foco ao lado (hero), chips de situação (Todos, Instalados, Tenho,
   Quero, Joguei, Jogando, Finalizados) e a ordem. Tenho vale na plataforma do cartão (Switch · Tenho), como no filtro único. */
import {$, button} from "./dom.js";
import {casaSituacao} from "./filtro.js";
import {openGame} from "./game.js";
import {ORDERS, SORTERS, norm} from "./library.js";
import {openChoicePanel} from "./panel.js";
import {cardGames, posseTexto, state} from "./state.js";
import {openToolById} from "./tools.js";
export const CHIPS = [["todos", "Todos"], ["instalados", "Instalados"], ["tenho", "Tenho"], ["quero", "Quero"], ["joguei", "Joguei"], ["jogando", "Jogando"], ["finalizado", "Finalizados"]];
const ondeDo = code => ["switch", "ps4", "xbox", "switch2"].includes(code) ? [code] : ["steam", "pc"].includes(code) ? ["pc"] : [];
export function casaChip(g, chip, code) {
  if (!chip || chip === "todos") return true;
  if (chip === "quero") return !!g.desejo;
  if (chip === "instalados") return !!g.local;
  return casaSituacao(g, {onde: ondeDo(code), situacao: [chip], genero: [], quem: []});
}
export const gridItems = () => state.items.filter(g => casaChip(g, state.chip, state.code) && (!state.query || norm(g.name).includes(norm(state.query))))
  .sort(SORTERS[state.order || "name"] || SORTERS.name);
// "Instalados" só aparece onde há o que instalar (PS4, Switch e afins nunca têm nada neste PC).
const chipsVisiveis = () => CHIPS.filter(([id]) => id !== "instalados" || state.items.some(g => g.local));
// Chips na faixa de filtros rápidos (LB/RB também correm por eles) e o botão da ordem.
export function renderChips(changed) {
  const nav = $("quick"); nav.replaceChildren(); nav.hidden = false;
  for (const [id, label] of chipsVisiveis()) {
    const n = state.items.filter(g => casaChip(g, id, state.code)).length;
    const b = button(`${label} (${n.toLocaleString("pt-BR")})`, () => { state.chip = id; changed(); $("quick").querySelector('[aria-pressed="true"]')?.focus(); }, (state.chip || "todos") === id);
    b.dataset.quick = id; b.className = "chip"; nav.append(b);
  }
  const atual = ORDERS.find(([id]) => id === (state.order || "name"))?.[1] || "Nome";
  const ordem = button(`${atual} ▾`, () => openChoicePanel("Ordem", [{items: ORDERS.filter(([id]) => id !== "platform").map(([id, l]) => [id, l])}], state.order || "name", id => { state.order = id; changed(); $("quick").querySelector("[data-ordem]")?.focus(); }, ordem));
  ordem.dataset.ordem = "1"; ordem.className = "chip"; ordem.setAttribute("aria-haspopup", "dialog"); nav.append(ordem);
  // O cartão de Sistemas só mostra "!" ou "✗": aqui está o porquê, sem precisar procurar em Mais › Saúde do acervo.
  const saude = state.sistemaInfo?.code === state.code ? state.sistemaInfo.saude : null;
  if (!saude?.secoes?.length) return;
  const aviso = button(`${saude.estado === "problema" ? "✗" : "!"} ${saude.texto}`, () => abrirPendencias(saude, aviso));
  aviso.dataset.saude = saude.estado; aviso.className = `chip saude-${saude.estado}`; aviso.setAttribute("aria-haspopup", "dialog"); nav.append(aviso);
}
// Cada pendência abre a ficha do jogo; sem ficha (arquivo que o catálogo não mostra), abre a Saúde do acervo.
function abrirPendencias(saude, aviso) {
  const itens = saude.secoes.flatMap(s => s.itens);
  openChoicePanel(`Pendências de ${state.sistemaInfo.nome}`, saude.secoes.map(s => ({heading: s.titulo, dica: s.fazer,
    items: s.itens.map(i => [itens.indexOf(i), i.detalhe ? `${i.nome} · ${i.detalhe}` : i.nome])})), null, n => {
    const nome = norm(itens[n].nome), g = state.items.find(x => [x.name, x.romName, x.driveName].some(y => y && norm(y) === nome));
    if (g) openGame(g, aviso); else openToolById("saude");
  }, aviso);
}
export function cycleChip(delta) {
  const chips = chipsVisiveis(), i = Math.max(0, chips.findIndex(([id]) => id === (state.chip || "todos")));
  state.chip = chips[(i + delta + chips.length) % chips.length][0];
}
// Situação no cartão em foco, com o mesmo critério dos chips: "Tenho" só quando é neste console; possuído em outra
// plataforma diz onde.
export function situacaoNo(g, code) {
  const t = g.tracking || {};
  if (g.desejo) return "Quero";
  if (t.finalizado) return "Finalizado";
  if (t.iniciado) return "Jogando";
  if (casaChip(g, "tenho", code)) return "Tenho";
  if (t.tenho_em?.length) return `Tenho no ${t.tenho_em.map(x => x.rotulo).join(" · ")}`;
  return t.joguei_em?.length ? "Joguei" : "";
}
// Hero: a capa e os dados do jogo em foco; sem foco numa capa, o primeiro da seleção.
export function showHero(g) {
  const hero = $("system-hero"); hero.style.setProperty("--c", state.sistemaInfo?.cor || "#253044");
  const art = $("system-hero-art");
  art.style.backgroundImage = g?.cover ? `url(${JSON.stringify(g.cover)})` : "none"; art.classList.toggle("vazio", !g?.cover);
  $("system-hero-title").textContent = g ? g.name : state.sistemaInfo?.nome || "";
  const t = g?.tracking || {};
  $("system-hero-meta").textContent = [g ? situacaoNo(g, state.code) : "", t.genero, (t.lancamento || "").slice(0, 4), t.nota != null ? `nota ${String(t.nota).replace(".", ",")}` : ""].filter(Boolean).join(" · ");
  $("system-hero-posse").textContent = g ? posseTexto(t) : "";
}
document.addEventListener("focusin", e => {
  if (state.kind !== "system") return;
  const card = e.target instanceof HTMLElement && e.target.closest?.("#gallery .game"); const g = card && cardGames.get(card);
  if (g) showHero(g);
});
