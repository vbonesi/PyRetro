import {$} from "./dom.js";
let csrf;
// Catálogo, Desejados e sistemas somam ~6 MB e eram rebaixados a cada tela. Ficam em memória até algo gravar (POST,
// job ou sessão de jogo), a janela voltar a ter foco, o "Atualizar" ou o prazo (a sincronização da nuvem e o app
// do celular mudam o acervo por fora).
export const CACHE_MS = 3 * 60 * 1000;
const memo = new Map();
export function cached(url) {
  const hit = memo.get(url);
  if (hit && Date.now() - hit.at < CACHE_MS) return hit.promise;
  const entry = {at: Date.now(), promise: api(url)};
  memo.set(url, entry);
  entry.promise.catch(() => { if (memo.get(url) === entry) memo.delete(url); });
  return entry.promise;
}
export const invalidate = () => memo.clear();
let saiu = false;
addEventListener("blur", () => { saiu = true; });
addEventListener("focus", () => { if (saiu) { saiu = false; invalidate(); } });
export async function api(url, body, retried = false) {
  if (body !== undefined) invalidate();  // antes: uma leitura durante a gravação não pode ficar guardada
  const options = body === undefined ? {} : {method: "POST", headers: {
    "Content-Type": "application/json", "X-PyRetro-CSRF": csrf || (csrf = (await api("/api/csrf")).token),
  }, body: JSON.stringify(body)};
  // Falhas de rede e respostas que não são JSON chegavam à tela em inglês, no texto do navegador.
  let response;
  try { response = await fetch(url, options); } catch (_) { throw new Error("sem conexão com o PyRetro; confira se o serviço está no ar"); }
  // Servidor reiniciado gera token novo: busca de novo e repete uma vez, sem exigir recarregar a página.
  if (response.status === 403 && body !== undefined && !retried) { csrf = null; return api(url, body, true); }
  let data;
  try { data = await response.json(); } catch (_) { throw new Error(`o PyRetro respondeu algo inesperado (HTTP ${response.status})`); }
  if (body !== undefined) invalidate();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}
// Job do servidor (SSE): devolve o resultado final e repassa cada evento a `progress`.
export async function runJob(url, body, progress = () => {}) {
  const {job} = await api(url, body);
  return new Promise(resolve => {
    const stream = new EventSource(`/api/fetch/stream?job=${encodeURIComponent(job)}`);
    const result = {ok: true, lines: [], message: ""};
    stream.onmessage = e => {
      const data = JSON.parse(e.data); progress(data);
      if (data.type === "log") result.lines.push(data.line);
      if (data.type === "system_done") { result.ok = data.result.ok !== false; result.message = data.result.message || ""; }
      if (data.type === "error") { result.ok = false; result.message = data.message || "falha"; }
      if (data.type === "job_done") { invalidate(); stream.close(); resolve(result); }
    };
    stream.onerror = () => { stream.close(); resolve({...result, ok: false, message: result.message || "A conexão com o servidor caiu; confira o resultado antes de repetir."}); };
  });
}
export async function refreshCsrf() { csrf = (await api("/api/csrf")).token; return csrf; }
