/* Ícones de traço único (24×24, currentColor), no lugar dos emojis de interface (R5 do plano de 07/12/2026). */
export const PATHS = {
  folder: "M3 6.5h6l2 2h10v10.5H3z",
  save: "M5 3.5h11l3 3V20.5H5zM8 3.5v5h7v-5M8 20.5v-6h8v6",
  phone: "M8 2.5h8a1.5 1.5 0 0 1 1.5 1.5v16A1.5 1.5 0 0 1 16 21.5H8A1.5 1.5 0 0 1 6.5 20V4A1.5 1.5 0 0 1 8 2.5zM11 18.5h2",
  cloud: "M7 18.5h10a4 4 0 0 0 .6-7.95A5.5 5.5 0 0 0 7.1 9.6 4.5 4.5 0 0 0 7 18.5z",
  brush: "M14.5 4.5l5 5-8 8-5-5zM6.5 12.5l-3 7 7-3",
  plus: "M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18zM12 8v8M8 12h8",
  books: "M4 4h4.5v16H4zM10.5 4H15v16h-4.5zM16.6 5.4l4.2-1.1 3 14.3-4.2 1.1z",
  image: "M3.5 5h17v14h-17zM3.5 16l5-5 4 4 3-3 5 5M15.5 9h.01",
  wrench: "M14.5 6.2a4.2 4.2 0 0 0-5.4 5.3L3.5 17.1 6.9 20.5l5.6-5.6a4.2 4.2 0 0 0 5.3-5.4l-2.7 2.7-2.6-.7-.7-2.6z",
  gear: "M12 9a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1",
  pulse: "M2.5 12h4l2-5 4 10 2-5h7",
  flag: "M5 21V4M5 4h11l-2 4 2 4H5",
  pad: "M7 8h10a4 4 0 0 1 4 4v1.5a2.5 2.5 0 0 1-4.3 1.7L15.5 14h-7l-1.2 1.2A2.5 2.5 0 0 1 3 13.5V12a4 4 0 0 1 4-4zM8 10v3M6.5 11.5h3M16 11h.01M18 12.5h.01",
  dice: "M7.5 3.5h9a4 4 0 0 1 4 4v9a4 4 0 0 1-4 4h-9a4 4 0 0 1-4-4v-9a4 4 0 0 1 4-4zM8.5 8.5h.01M15.5 15.5h.01M12 12h.01",
  retro: "M12 4h0M6 4h12v16H6zM9 4v5h6V4M9 20v-4h6v4",
  heart: "M12 20.5s-8-4.9-8-10.7A4.4 4.4 0 0 1 12 7a4.4 4.4 0 0 1 8 2.8c0 5.8-8 10.7-8 10.7z",
  play: "M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18zM10 8.5l5.5 3.5-5.5 3.5z",
  trophy: "M8 4h8v5a4 4 0 0 1-8 0zM8 6H4.5a3.5 3.5 0 0 0 3.6 4M16 6h3.5a3.5 3.5 0 0 1-3.6 4M12 13v4M8.5 20.5h7",
  clock: "M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18zM12 7.5V12l3 2",
  check: "M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18zM8 12.5l2.7 2.7L16.5 9.5",
  star: "M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8l-5.4 2.9 1.1-6.1L3.2 9.4l6.1-.8z",
  tv: "M3 7h18v11H3zM8 3.5 12 7l4-3.5M8.5 21h7",
  chart: "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3",
  home: "M3 11.5 12 4l9 7.5M5.5 10v10h13V10M10 20v-5.5h4V20",
};
export function strokeIcon(kind, className = "line-icon") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("class", className);
  for (const [k, v] of Object.entries({fill: "none", stroke: "currentColor", "stroke-width": "1.8", "stroke-linecap": "round", "stroke-linejoin": "round"})) svg.setAttribute(k, v);
  path.setAttribute("d", PATHS[kind] || PATHS.pad); svg.append(path); return svg;
}
// Símbolo grande de cartão (ferramentas, sortear, estatísticas): ícone de traço numa caixa.
export function symbolBox(kind) { const span = document.createElement("span"); span.className = "system-symbol"; span.append(strokeIcon(kind, "symbol-icon")); return span; }
