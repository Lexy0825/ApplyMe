import { LegalPage } from "../components/LegalPage";

export default function Privacy() {
  return (
    <LegalPage
      title="Informativa privacy"
      updated="28 novembre 2026"
      intro={
        <>
          ApplyMe tratta dati che riguardano la tua vita professionale: CV, esperienze,
          candidature. Questa informativa spiega quali dati raccogliamo, perché, per quanto
          tempo e come esercitare i tuoi diritti (Regolamento UE 2016/679, articoli 13 e 14).
        </>
      }
    >
      <h2>1. Titolare del trattamento</h2>
      <p>
        Titolare: <strong>[DA COMPILARE: ragione sociale]</strong>,{" "}
        <strong>[DA COMPILARE: indirizzo]</strong>, P.IVA <strong>[DA COMPILARE]</strong>.
        Referente privacy: <strong>[DA COMPILARE: email privacy]</strong>. Non è stato nominato un
        Responsabile della protezione dei dati (DPO) perché non ricorrono i presupposti
        dell&apos;art. 37 GDPR; la casella sopra è presidiata dal titolare.
      </p>

      <h2>2. Quali dati trattiamo</h2>
      <h3>Dati di account</h3>
      <p>
        Indirizzo email, password (conservata in forma cifrata dal fornitore di
        autenticazione, mai in chiaro sui nostri sistemi), nome, stato di conferma
        dell&apos;email, timestamp dei consensi (cookie necessari, marketing), date di
        accesso.
      </p>
      <h3>Dati professionali che scegli di fornire</h3>
      <ul>
        <li>il file del CV in PDF che carichi e il testo estratto da quel file;</li>
        <li>
          i campi normalizzati del profilo (ruoli, competenze, lingue, località, seniority,
          esperienze, istruzione) con l&apos;indicazione della provenienza di ogni valore;
        </li>
        <li>i link professionali che aggiungi (portfolio, profilo LinkedIn);</li>
        <li>
          le versioni del CV, le proposte di adattamento, le lettere di presentazione e la
          cronologia delle candidature che registri.
        </li>
      </ul>
      <p>
        Non richiediamo e non vogliamo dati di categorie particolari (art. 9 GDPR): salute,
        convinzioni, orientamento sessuale, origini etniche, appartenenza sindacale, dati
        biometrici. Se il tuo CV li contiene, li trattiamo solo perché presenti nel documento
        che ci hai consegnato, e ti invitiamo a rimuoverli. Non trattiamo dati di terzi: se il
        CV contiene referenze o contatti di altre persone, la responsabilità della
        trasmissione è tua.
      </p>
      <h3>Dati di pagamento</h3>
      <p>
        Non vediamo né conserviamo il numero della carta. Il pagamento è gestito da{" "}
        <strong>[DA COMPILARE: fornitore pagamenti]</strong>, che ci restituisce solo identificativi di transazione,
        importo, valuta, stato e ultime quattro cifre. I dati fiscali necessari alla
        fatturazione sono conservati per legge.
      </p>
      <h3>Richieste di enti e scuole</h3>
      <p>
        Se un ente compila il modulo &quot;Richiedi una demo&quot; conserviamo il nome
        dell&apos;ente, il tipo di ente, il ruolo della persona che scrive, l&apos;email di
        lavoro, il numero di utenti da attivare, gli estremi dell&apos;autorizzazione (solo
        per le agenzie per il lavoro), il messaggio, il consenso e la data. Non chiediamo e
        non vogliamo dati di studenti o candidati in quel modulo. Base giuridica: consenso e
        interesse legittimo a rispondere alla richiesta. Conservazione:{" "}
        <strong>[DA COMPILARE: durata, es. 24 mesi]</strong>.
      </p>
      <h3>Dati tecnici</h3>
      <p>
        Indirizzo IP, identificativo di richiesta, tipo di browser, pagine richieste ed
        errori. I log applicativi sono in formato strutturato e <strong>redigono</strong> per
        chiave i contenuti personali (testo del CV, lettere, email, token): non contengono il
        testo dei tuoi documenti.
      </p>

      <h2>3. Finalità e basi giuridiche</h2>
      <table>
        <thead>
          <tr>
            <th>Finalità</th>
            <th>Base giuridica</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Creare l&apos;account, erogare ricerca annunci, adattamento CV, lettere</td>
            <td>Esecuzione del contratto — art. 6(1)(b)</td>
          </tr>
          <tr>
            <td>Conservare CV e versioni per mostrarteli nelle sessioni successive</td>
            <td>Esecuzione del contratto — art. 6(1)(b)</td>
          </tr>
          <tr>
            <td>Sicurezza, prevenzione di abusi e frodi, rate limiting, audit</td>
            <td>Legittimo interesse — art. 6(1)(f)</td>
          </tr>
          <tr>
            <td>Adempimenti fiscali e contabili sui pagamenti</td>
            <td>Obbligo legale — art. 6(1)(c)</td>
          </tr>
          <tr>
            <td>Email di prodotto e aggiornamenti commerciali</td>
            <td>Consenso revocabile — art. 6(1)(a)</td>
          </tr>
          <tr>
            <td>Statistiche aggregate non riconducibili a persone</td>
            <td>Legittimo interesse — art. 6(1)(f)</td>
          </tr>
        </tbody>
      </table>
      <p>
        Il consenso al marketing è separato, non preselezionato e non è mai dedotto dal
        consenso ai cookie tecnici. Puoi revocarlo in qualsiasi momento da Impostazioni o dal
        link di disiscrizione presente in ogni email.
      </p>

      <h2>4. Decisioni automatizzate e intelligenza artificiale</h2>
      <p>
        Il punteggio di affinità tra il tuo profilo e un annuncio è calcolato con una formula
        deterministica e spiegata (competenze, ruolo, seniority, località, attività recente,
        lingue): non decide nulla al posto tuo e non produce effetti giuridici. Le proposte di
        modifica al CV sono generate da un modello linguistico, restano proposte e richiedono
        la tua approvazione esplicita prima di diventare una versione utilizzabile. Nessuna
        candidatura viene inviata senza un tuo comando.
      </p>
      <p>
        <strong>Il testo del CV viene inviato a un provider di modelli linguistici esterno</strong>{" "}
        (Groq) per tre operazioni: <strong>estrazione del profilo</strong> dal documento,{" "}
        <strong>adattamento del CV</strong> all&apos;annuncio scelto e <strong>stesura della
        lettera</strong> di presentazione. Insieme al testo del CV inviamo il titolo e i requisiti
        dell&apos;annuncio. Non inviamo il tuo nome, il tuo indirizzo email, i tuoi contatti o
        identificativi di account. Questa è l&apos;unica finalità per cui il testo lascia i nostri
        sistemi; il provider non è autorizzato a usarlo per addestrare i propri modelli secondo i
        propri termini di servizio. Se non vuoi che il CV sia trattato in questo modo, non usare le
        funzioni di estrazione profilo, adattamento e lettera.
      </p>
      <p>
        Non usiamo processi decisionali automatizzati che producano effetti giuridici o
        incidano in modo significativo sulla tua persona ai sensi dell&apos;art. 22 GDPR.
        Dettagli tecnici in <a href="/ai-act">Trasparenza AI</a>.
      </p>

      <h2>5. Con chi condividiamo i dati</h2>
      <p>
        Trattiamo i dati con fornitori che agiscono come responsabili del trattamento ai sensi
        dell&apos;art. 28 GDPR, vincolati da accordi (DPA) e, dove serve, da clausole
        contrattuali standard per i trasferimenti extra-UE.
      </p>
      <table>
        <thead>
          <tr>
            <th>Fornitore</th>
            <th>Ruolo</th>
            <th>Dati</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Supabase</td>
            <td>Database, autenticazione, storage privato dei PDF</td>
            <td>Account, profilo, CV, versioni, candidature — regione UE</td>
          </tr>
          <tr>
            <td>Groq</td>
            <td>Inferenza del modello linguistico per adattamento CV e lettere</td>
            <td>Testo del CV e dell&apos;annuncio, senza email né identificativi di account</td>
          </tr>
          <tr>
            <td>Stripe</td>
            <td>Pagamenti e ricevute</td>
            <td>Dati di pagamento e fiscali</td>
          </tr>
          <tr>
            <td>[DA COMPILARE: fornitore email]</td>
            <td>Email transazionali (conferma account, notifiche)</td>
            <td>Email, nome, stato degli invii</td>
          </tr>
          <tr>
            <td>[DA COMPILARE: hosting]</td>
            <td>Esecuzione dell&apos;API e dei servizi PDF</td>
            <td>Richieste HTTP e log tecnici redatti</td>
          </tr>
        </tbody>
      </table>
      <p>
        Non vendiamo dati personali, non li cediamo a inserzionisti e non li usiamo per
        addestrare modelli. Il fornitore di inferenza non conserva i prompt oltre il tempo
        tecnico necessario alla risposta secondo i propri termini.
      </p>
      <p>
        Le aziende sul portale business <strong>non</strong> ricevono il tuo CV, il tuo nome
        o i tuoi contatti: vedono solo una proiezione pseudonima e strutturata, e solo se hai
        attivato l&apos;apposita opzione (spenta per impostazione predefinita). I contatti
        vengono condivisi solo dopo un tuo consenso esplicito per quella specifica richiesta.
      </p>

      <h2>6. Per quanto tempo</h2>
      <ul>
        <li>Account e profilo: fino alla cancellazione dell&apos;account.</li>
        <li>
          CV, versioni, lettere e candidature: fino a quando non li elimini o non elimini
          l&apos;account; nessuna cancellazione automatica silenziosa.
        </li>
        <li>Log tecnici: 30 giorni, salvo indagini di sicurezza.</li>
        <li>Dati fiscali e di fatturazione: 10 anni, come imposto dalla legge.</li>
        <li>
          Copie di backup: fino a 30 giorni dalla cancellazione, poi sovrascritte dal ciclo
          di rotazione.
        </li>
        <li>
          Token di conferma e consensi pre-conferma: 7 giorni, poi scadono e vanno richiesti
          di nuovo.
        </li>
      </ul>

      <h2>7. Sicurezza</h2>
      <p>
        Isolamento per utente applicato a livello di database (Row Level Security), bucket
        privato per i PDF con percorsi per utente e URL firmati a scadenza, cifratura in
        transito, credenziali amministrative solo server-side, principio del minimo
        privilegio, verifica del token su ogni richiesta e identificativo utente mai accettato
        dal corpo della richiesta. I PDF caricati vengono ispezionati e ripuliti da contenuti
        attivi da un servizio isolato che non ha accesso al database.
      </p>

      <h2>8. I tuoi diritti</h2>
      <p>
        Puoi chiedere accesso, rettifica, cancellazione, limitazione, opposizione e
        portabilità, oltre a revocare il consenso in qualsiasi momento. Due diritti sono
        eseguibili direttamente dall&apos;app, senza scriverci:{" "}
        <strong>esportazione</strong> di tutti i tuoi dati e <strong>cancellazione</strong>{" "}
        dell&apos;account con i relativi documenti.
      </p>
      <p>
        Rispondiamo entro un mese dalla richiesta, prorogabile di due mesi in casi complessi
        con comunicazione motivata. Se ritieni che il trattamento violi la normativa puoi
        proporre reclamo al Garante per la protezione dei dati personali (
        <a href="https://www.garanteprivacy.it" target="_blank" rel="noreferrer">
          garanteprivacy.it
        </a>
        ) o all&apos;autorità di controllo del tuo Stato di residenza.
      </p>

      <h2>9. Età minima</h2>
      <p>
        Il servizio è riservato a persone maggiorenni. Non trattiamo consapevolmente dati di
        minori di 18 anni; se ci risultasse un account di questo tipo lo chiuderemmo.
      </p>

      <h2>10. Modifiche</h2>
      <p>
        Se cambiamo finalità o fornitori aggiorniamo questa pagina e, per le modifiche
        sostanziali, avvisiamo via email prima che entrino in vigore. La data in alto indica
        l&apos;ultima revisione.
      </p>
    </LegalPage>
  );
}
