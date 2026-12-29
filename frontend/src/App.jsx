import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import "./App.css";

const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

const EJEMPLOS = [
  "¿Cómo se evalúa IISSI 1?",
  "¿Cuántas convocatorias tengo por asignatura?",
  "¿Qué nota mínima necesito en el examen de PGPI?",
];

function Fuentes({ fuentes }) {
  if (fuentes.length === 0) return null;
  return (
    <details className="fuentes">
      <summary>Fragmentos consultados ({fuentes.length})</summary>
      <ul>
        {fuentes.map((f, i) => (
          <li key={i}>
            <strong>{f.siglas}</strong> · {f.apartado} · pág. {f.pagina}
            {f.curso && ` · ${f.curso}`}
          </li>
        ))}
      </ul>
    </details>
  );
}

export default function App() {
  const [mensajes, setMensajes] = useState([]); // {rol: "usuario" | "asistente" | "error", texto, fuentes}
  const [pregunta, setPregunta] = useState("");
  const [cargando, setCargando] = useState(false);
  const [asignaturas, setAsignaturas] = useState([]); // [{siglas, asignatura}] para el selector
  const [siglas, setSiglas] = useState(""); // "" = todas las asignaturas
  const final = useRef(null);

  // Baja al último mensaje cada vez que llega uno nuevo
  useEffect(() => {
    final.current?.scrollIntoView({ behavior: "smooth" });
  }, [mensajes, cargando]);

  // Al abrir la página pedimos la lista de asignaturas una sola vez ([] = sin dependencias)
  useEffect(() => {
    fetch(`${API}/asignaturas`)
      .then((res) => res.json())
      .then(setAsignaturas)
      .catch(() => setAsignaturas([])); // sin API el selector queda solo con "Todas"
  }, []);

  async function enviar(texto) {
    const q = texto.trim();
    if (q.length < 3 || cargando) return;
    setMensajes((m) => [...m, { rol: "usuario", texto: q, siglas }]);
    setPregunta("");
    setCargando(true);
    try {
      const res = await fetch(`${API}/preguntar`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pregunta: q, siglas: siglas || null }),
      });
      if (!res.ok) throw new Error(`El servidor respondió ${res.status}`);
      const datos = await res.json();
      setMensajes((m) => [...m, { rol: "asistente", texto: datos.respuesta, fuentes: datos.fuentes }]);
    } catch (error) {
      setMensajes((m) => [...m, { rol: "error", texto: `No he podido responder: ${error.message}. ¿Está la API arrancada?` }]);
    } finally {
      setCargando(false);
    }
  }

  return (
    <div className="app">
      <header>
        <h1>AsistenteUS</h1>
        <p>Dudas sobre proyectos docentes y normativa de evaluación de la Universidad de Sevilla</p>
      </header>

      <main className="chat">
        {mensajes.length === 0 && (
          <div className="bienvenida">
            <p>Pregúntame por la evaluación de una asignatura. Elígela abajo o nombra sus siglas en la pregunta.</p>
            {EJEMPLOS.map((e) => (
              <button key={e} className="ejemplo" onClick={() => enviar(e)}>{e}</button>
            ))}
          </div>
        )}

        {mensajes.map((m, i) => (
          <div key={i} className={`mensaje ${m.rol}`}>
            {m.rol === "asistente" ? (
              <>
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.texto}</ReactMarkdown>
                <Fuentes fuentes={m.fuentes} />
              </>
            ) : (
              <>
                {m.siglas && <span className="etiqueta">{m.siglas}</span>}
                <p>{m.texto}</p>
              </>
            )}
          </div>
        ))}

        {cargando && <div className="mensaje asistente pensando">Buscando en los proyectos docentes…</div>}
        <div ref={final} />
      </main>

      <form className="entrada" onSubmit={(e) => { e.preventDefault(); enviar(pregunta); }}>
        <select
          value={siglas}
          onChange={(e) => setSiglas(e.target.value)}
          disabled={cargando}
          title="Asignatura sobre la que preguntas"
        >
          <option value="">Todas las asignaturas</option>
          {asignaturas.map((a) => (
            <option key={a.siglas} value={a.siglas}>{a.siglas} · {a.asignatura}</option>
          ))}
        </select>
        <input
          value={pregunta}
          onChange={(e) => setPregunta(e.target.value)}
          placeholder="Escribe tu pregunta…"
          maxLength={500}
          disabled={cargando}
        />
        <button type="submit" disabled={cargando || pregunta.trim().length < 3}>Enviar</button>
      </form>

      <footer>Respuestas generadas con IA a partir de documentos oficiales. Comprueba siempre la fuente citada.</footer>
    </div>
  );
}
