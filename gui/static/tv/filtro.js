/* Filtro único (S3 do plano de 27/11/2026): as mesmas regras de core/filtro.py, aplicadas ao catálogo já carregado.
   Quatro seções combinadas por E (onde, situação, gênero, texto); dentro de cada seção, as opções marcadas valem OU.
   Com plataforma moderna em "onde", Tenho/Quero valem naquela plataforma. O último filtro fica guardado por tela. */
import {RETRO_CONSOLES, RODA, SISTEMAS_CONSOLES, rodaMatch, state} from "./state.js";

export const SITUACOES = [["tenho", "Tenho"], ["quero", "Quero"], ["joguei", "Joguei"], ["jogando", "Jogando"], ["nao_comecei", "Não comecei"], ["finalizado", "Finalizado"]];
export const ONDE = [["aqui", "Neste PC"], ...RODA, ...[...SISTEMAS_CONSOLES, ...RETRO_CONSOLES].map(([id, label]) => [`retro:${id}`, label])];
export const QUEM = [["victor", "Victor"], ["thici", "Thici"], ["ambos", "Os dois"]];
export const vazio = () => ({onde: [], situacao: [], genero: [], quem: []});
export const ativo = f => f.onde.length + f.situacao.length + f.genero.length + (f.quem || []).length > 0;
const RETRO = RETRO_CONSOLES.map(([id]) => id), MODERNAS = RODA.map(([id]) => id);
const t = g => g.tracking || {};
const tenhoEm = g => new Set((t(g).tenho_em || []).map(x => x.plataforma));
const retroComRom = g => RETRO.includes(g.code) && !!(g.local || g.driveName || g.downloadName);
const queroEm = g => {
  if (t(g).jogar?.estado !== "quero") return new Set();
  const s = new Set(MODERNAS.filter(id => t(g).onde_roda?.[id]?.existe === true));
  if (!s.size && t(g).jogar.plataforma) s.add(t(g).jogar.plataforma);
  return s;
};
const cruza = (a, lista) => lista.some(x => a.has(x));
// "Joguei" (11/12/2026, igual a core/filtro._joguei): com plataforma moderna em "onde", jogou nela sem ter; sem, qualquer "joguei em…" ou o estado "joguei".
const jogueiEm = g => new Set((t(g).joguei_em || []).map(x => x?.plataforma));
const joguei = (g, modernas) => modernas.length ? cruza(jogueiEm(g), modernas) : jogueiEm(g).size > 0 || t(g).jogar?.estado === "joguei";
export const casaOnde = (g, f) => !f.onde.length || f.onde.some(o => o === "aqui" ? !!g.local : rodaMatch(g, o));
export function casaSituacao(g, f) {
  if (!f.situacao.length) return true;
  const modernas = f.onde.filter(o => MODERNAS.includes(o)), tr = t(g);
  return f.situacao.some(s => s === "tenho" ? (modernas.length ? cruza(tenhoEm(g), modernas) : tenhoEm(g).size > 0 || retroComRom(g))
    : s === "quero" ? (modernas.length ? cruza(queroEm(g), modernas) : queroEm(g).size > 0)
    : s === "joguei" ? joguei(g, modernas)
    : s === "jogando" ? !!tr.iniciado && !tr.finalizado : s === "nao_comecei" ? !tr.iniciado && !tr.finalizado : !!tr.finalizado);
}
// `sem_outra` (atalhos Switch e PS4): com plataforma moderna em "onde", tira o que já é meu em outra plataforma moderna.
export function casaSemOutra(g, f) {
  const modernas = f.onde.filter(o => MODERNAS.includes(o));
  return !(f.sem_outra && modernas.length && [...tenhoEm(g)].some(p => !modernas.includes(p)));
}
export const casaGenero = (g, f) => !f.genero.length || f.genero.includes(t(g).genero);
// Quem joga: "victor" e "thici" incluem os marcados como "ambos" (mesma regra de core/filtro.py).
export const casaQuem = (g, f) => !(f.quem || []).length || (!!t(g).quem && f.quem.some(q => q === t(g).quem || (t(g).quem === "ambos" && ["victor", "thici"].includes(q))));
const SECOES = {onde: casaOnde, situacao: casaSituacao, genero: casaGenero, quem: casaQuem, sem_outra: casaSemOutra};
// Com algum filtro ativo, ROM sem card (sem `id`) não entra: mesma regra de core/filtro.py.
export const aplicar = (items, f, ignorar) => items.filter(g => (!ativo(f) || !!g.id) && Object.entries(SECOES).every(([nome, fn]) => nome === ignorar || fn(g, f)));
// Contagem de cada opção com as outras seções aplicadas e a própria seção solta (como em /api/filtro).
export function contagens(items, f) {
  const out = {total: aplicar(items, f).length, onde: {}, situacao: {}, genero: {}, quem: {}};
  for (const [nome, ids] of [["onde", ONDE.map(([id]) => id)], ["situacao", SITUACOES.map(([id]) => id)]]) {
    const base = aplicar(items, f, nome);
    for (const id of ids) out[nome][id] = base.filter(g => SECOES[nome](g, {...f, [nome]: [id]})).length;
  }
  { const base = aplicar(items, f, "quem"); for (const [id] of QUEM) out.quem[id] = base.filter(g => casaQuem(g, {...f, quem: [id]})).length; }
  for (const g of aplicar(items, f, "genero")) { const n = t(g).genero; if (n) out.genero[n] = (out.genero[n] || 0) + 1; }
  return out;
}
export const rotulo = (secao, id) => (secao === "onde" ? ONDE : secao === "situacao" ? SITUACOES : secao === "quem" ? QUEM : []).find(([x]) => x === id)?.[1] || id;
export function alternar(f, secao, id) {
  const atual = f[secao] || [], lista = atual.includes(id) ? atual.filter(x => x !== id) : [...atual, id];
  return {...f, [secao]: lista};
}
// Memória do último filtro por tela ("library", "wishlist").
const chave = kind => `pyretro.filtro.${kind}`;
export function guardado(kind) {
  try {
    const f = JSON.parse(localStorage.getItem(chave(kind)) || "null");
    return f && ["onde", "situacao", "genero"].every(k => Array.isArray(f[k])) ? {...f, quem: Array.isArray(f.quem) ? f.quem : []} : vazio();
  } catch (_) { return vazio(); }
}
export function guardar(kind, f) { try { localStorage.setItem(chave(kind), JSON.stringify(f)); } catch (_) { /* sem memória: só esta sessão */ } }

// Atalhos da página Sortear (iguais a /api/filtro/atalhos): só preenchem o filtro de uma tela.
export const ATALHOS = [
  {id: "tudo", icone: "dice", rotulo: "De tudo", tela: "library", filtro: {onde: [], situacao: [], genero: []}},
  {id: "retro", icone: "retro", rotulo: "Retrô", tela: "library", filtro: {onde: RETRO.map(id => `retro:${id}`), situacao: [], genero: []}},
  {id: "ps4", icone: "pad", rotulo: "Algo no PS4", tela: "library", filtro: {onde: ["ps4"], situacao: [], genero: [], sem_outra: true}},
  {id: "xbox", icone: "pad", rotulo: "Algo no Xbox", tela: "library", filtro: {onde: ["xbox"], situacao: ["tenho"], genero: []}},
  {id: "pc", icone: "tv", rotulo: "Algo no PC", tela: "library", filtro: {onde: ["pc"], situacao: ["tenho"], genero: []}},
  {id: "aqui", icone: "play", rotulo: "Jogar agora aqui", tela: "library", filtro: {onde: ["aqui"], situacao: ["jogando", "nao_comecei"], genero: []}},
  {id: "switch", icone: "pad", rotulo: "Algo no Switch hoje", tela: "library", filtro: {onde: ["switch"], situacao: [], genero: [], sem_outra: true}},
  {id: "desejos", icone: "heart", rotulo: "Da lista de desejos", tela: "wishlist", filtro: {onde: [], situacao: ["quero"], genero: []}, escolherPlataforma: true},
  {id: "continuar", icone: "play", rotulo: "Continuar", tela: "library", filtro: {onde: [], situacao: ["jogando"], genero: []}},
];
