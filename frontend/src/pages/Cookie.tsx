import { LegalPage } from "../components/LegalPage";

export default function Cookie() {
  return (
    <LegalPage
      title="Cookie policy"
      updated="18 novembre 2026"
      intro={
        <>
          ApplyMe usa solo ciò che serve a farti restare connesso e a ricordare le tue scelte.
          Non c&apos;è profilazione pubblicitaria, non ci sono pixel di terze parti e non
          installiamo strumenti di analisi comportamentale.
        </>
      }
    >
      <h2>1. Cosa sono cookie e storage locale</h2>
      <p>
        I cookie sono piccoli file che il browser conserva per un sito. Lo storage locale
        (localStorage) svolge una funzione simile ma non viene inviato automaticamente al
        server a ogni richiesta. Usiamo entrambi solo per le finalità elencate sotto.
      </p>

      <h2>2. Cosa usiamo davvero</h2>
      <table>
        <thead>
          <tr>
            <th>Nome / chiave</th>
            <th>Tipo</th>
            <th>Finalità</th>
            <th>Durata</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Sessione di autenticazione</td>
            <td>Storage locale, necessario</td>
            <td>Mantenere l&apos;accesso e rinnovare la sessione</td>
            <td>Fino a uscita o scadenza del token di refresh</td>
          </tr>
          <tr>
            <td>Consenso cookie</td>
            <td>Storage locale, necessario</td>
            <td>Ricordare che hai già visto il banner</td>
            <td>Fino a cancellazione</td>
          </tr>
          <tr>
            <td>Preferenze interfaccia (palette)</td>
            <td>Storage locale, funzionale</td>
            <td>Mantenere l&apos;aspetto scelto</td>
            <td>Fino a cancellazione</td>
          </tr>
          <tr>
            <td>Stato del tour guidato</td>
            <td>Storage locale, funzionale</td>
            <td>Non ripetere le indicazioni già viste</td>
            <td>Fino a cancellazione</td>
          </tr>
          <tr>
            <td>Token di conferma email in attesa</td>
            <td>Storage locale, necessario</td>
            <td>
              Conservare i consensi fra registrazione e conferma, senza scriverli
              sull&apos;account prima della verifica
            </td>
            <td>7 giorni</td>
          </tr>
        </tbody>
      </table>
      <p>
        Queste voci sono <strong>strettamente necessarie</strong> o funzionali: non
        richiedono consenso preventivo ai sensi dell&apos;art. 122 del Codice privacy, ma il
        banner te le segnala comunque.
      </p>

      <h2>3. Cosa non usiamo</h2>
      <ul>
        <li>nessun cookie pubblicitario o di retargeting;</li>
        <li>
          nessun pixel di social network, nessuna libreria di tracciamento di terze parti;
        </li>
        <li>nessuna profilazione per finalità di marketing comportamentale;</li>
        <li>
          nessuna condivisione di identificatori con broker di dati o inserzionisti.
        </li>
      </ul>

      <h2>4. Statistiche</h2>
      <p>
        Se in futuro introdurremo una misurazione degli accessi, la sceglieremo senza cookie
        e senza identificatori personali (conteggi aggregati lato server). Qualunque
        strumento che richieda consenso verrà attivato solo dopo un tuo assenso esplicito e
        questa pagina sarà aggiornata prima dell&apos;attivazione.
      </p>

      <h2>5. Come gestire o eliminare</h2>
      <p>
        Puoi cancellare cookie e storage locale dalle impostazioni del browser (Chrome, Safari,
        Firefox, Edge: sezione Privacy → Dati dei siti). Cancellare lo storage locale comporta
        la disconnessione dall&apos;account e la perdita delle preferenze di interfaccia, non
        dei dati conservati sul server.
      </p>
      <p>
        Per revocare il consenso al marketing non serve toccare i cookie: usa il link di
        disiscrizione nelle email o l&apos;interruttore in Impostazioni.
      </p>

      <h2>6. Contatti</h2>
      <p>
        Dubbi su cookie e tracciamento: <a href="mailto:privacy@example.com">privacy@example.com</a>.
        Vedi anche l&apos;<a href="/privacy">informativa privacy</a>.
      </p>
    </LegalPage>
  );
}
