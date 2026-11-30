/* Tamanho da interface. Uma variável CSS (--u) multiplica a fonte da raiz e as medidas em px; nada de `zoom`.
   Cada opção escolhe a "altura lógica" que a interface mostra: quanto menor, maiores os elementos.
   - Normal: 720 (o desenho de referência, igual em qualquer resolução);
   - Compacto: 960 em 1080p, 1200 em 4K (mais colunas e conteúdo);
   - Grande: 540 (TV distante);
   - Automático: 720p normal, 1080p compacto, 4K com escala maior (altura lógica 1200).
   A escolha fica neste aparelho (localStorage): o Switch pelo Moonlight e o PC têm telas diferentes. */
import {$, report} from "./dom.js";
export const ESCALAS = {auto: "Automático", compact: "Compacto (1080p)", normal: "Normal (720p)", large: "Grande (TV distante)"};
let preferencia = "auto";
try { const salva = localStorage.getItem("pyretro-escala"); if (salva in ESCALAS) preferencia = salva; } catch (_) {}
// Função pura: altura/largura da janela + opção -> {u, tight}. Celular em pé (largura ≤ 700) não escala.
export function calcularEscala(altura, largura, opcao = "auto") {
  if (largura <= 700) return {u: 1, tight: false, logica: altura};
  const denso = altura <= 1200 ? 960 : 1200;  // 1080p e 4K: o mesmo desenho denso, só mais pixels em 4K
  const logica = {normal: 720, compact: denso, large: 540}[opcao] ?? (altura <= 800 ? 720 : denso);
  const u = Math.min(3, Math.max(.6, altura / logica));
  return {u: Math.round(u * 1000) / 1000, tight: altura / u <= 800, logica};
}
export function aplicarEscala() {
  const {u, tight} = calcularEscala(innerHeight, innerWidth, preferencia), root = document.documentElement;
  root.style.setProperty("--u", String(u)); root.toggleAttribute("data-tight", tight);
  const rotulo = $("size-cycle"); if (rotulo) rotulo.textContent = `Tamanho da interface: ${ESCALAS[preferencia]}`;
}
export const escolhida = () => preferencia;
export function escolher(opcao) {
  if (!(opcao in ESCALAS)) return; preferencia = opcao;
  try { localStorage.setItem("pyretro-escala", opcao); } catch (_) {}
  aplicarEscala();
}
addEventListener("resize", aplicarEscala);
aplicarEscala();
if ($("size-cycle")) $("size-cycle").onclick = () => {
  const ordem = Object.keys(ESCALAS); escolher(ordem[(ordem.indexOf(preferencia) + 1) % ordem.length]);
  report(`Tamanho: ${ESCALAS[preferencia]}.`, false, "settings-status");
};
