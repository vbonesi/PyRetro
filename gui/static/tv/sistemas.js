/* Regra dos cartões da tela Sistemas (R1 do plano de 07/12/2026), espelho de core/sistemas.py e do SistemasRules.kt:
   que jogo cai em qual cartão. PC = Epic + GOG + Amazon e o que roda no PC sem loja; a Steam tem cartão próprio. */
const t = g => g.tracking || {};
const fontes = g => (t(g).fontes || []).map(String);
const lojasPc = g => new Set((t(g).tenho_em || []).filter(x => x.plataforma === "pc").map(x => String(x.loja || x.rotulo || "")));
export const ehSteam = g => fontes(g).includes("steam") || fontes(g).includes("wishlist:steam") || lojasPc(g).has("Steam");
export const ehPort = g => fontes(g).includes("port") || fontes(g).includes("wishlist:port");
const pcForaDaSteam = g => fontes(g).some(f => f.startsWith("heroic:")) || [...lojasPc(g)].some(l => l && l !== "Steam");
const noPc = g => (g.consoles || []).includes("pc") || t(g).onde_roda?.pc?.existe === true;
const MODERNOS = ["switch", "ps4", "xbox", "switch2"];
export function pertence(g, codigo) {
  if (MODERNOS.includes(codigo)) return (g.consoles || []).includes(codigo) || t(g).onde_roda?.[codigo]?.existe === true;
  if (codigo === "steam") return ehSteam(g);
  if (codigo === "pc") return pcForaDaSteam(g) || (noPc(g) && !ehSteam(g) && !ehPort(g));
  if (codigo === "jogando") return !!t(g).iniciado && !t(g).finalizado;
  if (codigo === "desejados") return !!g.desejo;
  if (codigo === "port") return ehPort(g);
  return (g.consoles || []).includes(codigo) || g.code === codigo;
}
export const doSistema = (items, codigo) => items.filter(g => pertence(g, codigo));
