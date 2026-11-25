import { LegalPage } from "../components/LegalPage";

export default function AiAct() {
  return (
    <LegalPage
      title="Trasparenza sull'intelligenza artificiale"
      updated="18 novembre 2026"
      intro={
        <>
          Questa pagina spiega, in modo verificabile, dove ApplyMe usa un modello linguistico,
          dove invece calcola tutto con regole esplicite, quali limiti ha e come chiedere una
          spiegazione. È l&apos;informativa che accompagna gli obblighi di trasparenza
          dell&apos;art. 50 del Regolamento UE 2024/1689 (AI Act), applicabili dal 2 agosto
          2026.
        </>
      }
    >
      <h2>1. Dove c&apos;è un&apos;AI generativa</h2>
      <table>
        <thead>
          <tr>
            <th>Funzione</th>
            <th>Tecnologia</th>
            <th>Cosa fa</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Estrazione del profilo dal CV</td>
            <td>Modello linguistico</td>
            <td>
              Trasforma testo libero in campi strutturati (ruoli, competenze, esperienze) con
              la citazione della sezione di origine
            </td>
          </tr>
          <tr>
            <td>Adattamento del CV</td>
            <td>Modello linguistico</td>
            <td>Propone modifiche puntuali in funzione dell&apos;annuncio, una per riga</td>
          </tr>
          <tr>
            <td>Lettera di presentazione</td>
            <td>Modello linguistico</td>
            <td>Genera una bozza modificabile, sbloccata solo dopo l&apos;approvazione del CV</td>
          </tr>
        </tbody>
      </table>

      <h2>2. Dove non c&apos;è AI generativa</h2>
      <table>
        <thead>
          <tr>
            <th>Funzione</th>
            <th>Come funziona</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Affinità profilo / annuncio</td>
            <td>
              Formula deterministica con pesi dichiarati (competenze 35%, ruolo 25%, seniority
              15%, località e modalità 10%, attività recente 10%, lingue 5%). Lo stesso input
              produce sempre lo stesso punteggio.
            </td>
          </tr>
          <tr>
            <td>Matching per le aziende</td>
            <td>
              Pre-filtro su indici del database, vincoli obbligatori, poi punteggio con lo
              stesso schema di pesi. Nessun modello linguistico decide la shortlist.
            </td>
          </tr>
          <tr>
            <td>Stime salariali</td>
            <td>
              Calcolo su annunci già presenti, mai presentato come dato dichiarato dalla
              fonte: l&apos;interfaccia distingue sempre i due casi.
            </td>
          </tr>
          <tr>
            <td>Controllo dei PDF</td>
            <td>
              Regole e librerie di parsing, nessuna inferenza; un OCR opzionale legge i PDF
              scansionati e lo dichiara nell&apos;output.
            </td>
          </tr>
        </tbody>
      </table>

      <h2>3. Cosa non facciamo</h2>
      <ul>
        <li>
          <strong>Nessuna inferenza di emozioni o stati psicologici</strong>, vietata
          dall&apos;art. 5 AI Act nei contesti di lavoro.
        </li>
        <li>
          Nessuna valutazione di &quot;personalità&quot;, &quot;affidabilità&quot; o
          &quot;fit culturale&quot; a partire da tratti personali.
        </li>
        <li>
          Nessuna decisione automatica di scarto: non rifiutiamo candidati e non decidiamo
          assunzioni. Nel portale aziende la shortlist è un ordine di lettura, non un esito.
        </li>
        <li>Nessun addestramento di modelli sui tuoi CV o sulle tue lettere.</li>
      </ul>

      <h2>4. Supervisione umana</h2>
      <p>
        Ogni modifica proposta va accettata o rifiutata singolarmente; il CV diventa una nuova
        versione solo dopo la tua approvazione; la lettera si sblocca solo dopo
        l&apos;approvazione del CV; l&apos;invio di una candidatura richiede un comando
        esplicito. Le aziende vedono un punteggio spiegato per componenti e devono comunque
        leggere e decidere. I profili candidati sono pseudonimi finché la persona non accetta
        la richiesta di contatto.
      </p>

      <h2>5. Trasparenza e spiegazioni</h2>
      <p>
        Nell&apos;interfaccia è sempre indicato quando un testo è generato o modificato
        automaticamente. Per il punteggio di affinità vedi il dettaglio delle componenti che lo
        compongono. Se vuoi una spiegazione sul ruolo dell&apos;automazione in un caso che ti
        riguarda, scrivi a <a href="mailto:ai@example.com">ai@example.com</a>: rispondiamo
        entro 30 giorni indicando quali dati sono stati usati, quali pesi hanno contribuito e
        quale intervento umano è previsto. I candidati contattati da un&apos;azienda possono
        chiedere la stessa spiegazione tramite l&apos;azienda o direttamente a noi.
      </p>

      <h2>6. Registri e tracciamento</h2>
      <p>
        Ogni esecuzione è registrata con identificativo, passi, tempi ed esito; le azioni
        rilevanti finiscono in un registro di audit senza payload personali. I log applicativi
        redigono il contenuto dei documenti. Questo permette di ricostruire cosa ha fatto il
        sistema in un caso specifico.
      </p>

      <h2>7. Limiti noti</h2>
      <ul>
        <li>
          Il modello può produrre affermazioni non vere: la rilettura umana è obbligatoria, non
          opzionale.
        </li>
        <li>
          L&apos;estrazione dal PDF dipende dalla qualità del documento; scansioni storte,
          multicolonna o lingue miste possono ridurre la precisione, e in quel caso lo
          segnaliamo.
        </li>
        <li>
          La copertura degli annunci dipende dalle fonti collegate: se una fonte non risponde
          lo dichiariamo, senza inventare risultati.
        </li>
      </ul>

      <h2>8. Aziende che usano il matching</h2>
      <p>
        Il matching per la selezione del personale rientra nell&apos;Allegato III dell&apos;AI
        Act. Le relative obbligazioni per i sistemi ad alto rischio sono state spostate dal
        Regolamento (UE) 2026/1744 al <strong>2 dicembre 2027</strong>; gli obblighi di
        trasparenza sono già in vigore. Forniamo alle aziende clienti la documentazione
        tecnica, la descrizione dei pesi e del funzionamento, i registri e il supporto per gli
        obblighi di sorveglianza umana. Restano in capo all&apos;azienda l&apos;uso corretto
        dello strumento, l&apos;informativa ai candidati e la valutazione d&apos;impatto.
      </p>

      <h2>9. Segnalazioni</h2>
      <p>
        Un comportamento inatteso, un output palesemente errato o un sospetto uso improprio:{" "}
        <a href="mailto:ai@example.com">ai@example.com</a>. Conserviamo la segnalazione e
        l&apos;identificativo dell&apos;esecuzione per analizzarla.
      </p>
    </LegalPage>
  );
}
