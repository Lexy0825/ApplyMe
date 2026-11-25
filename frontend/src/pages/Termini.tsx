import { LegalPage } from "../components/LegalPage";

export default function Termini() {
  return (
    <LegalPage
      title="Termini di servizio"
      updated="18 novembre 2026"
      intro={
        <>
          Queste condizioni regolano l&apos;uso di ApplyMe. In sintesi: il prodotto ti assiste,
          le decisioni restano tue, il CV che invii deve essere vero e i contenuti che generiamo
          vanno riletti prima di essere usati.
        </>
      }
    >
      <h2>1. Parti e oggetto</h2>
      <p>
        Il servizio è fornito da <strong>[Ragione sociale]</strong>, <strong>[indirizzo]</strong>,
        P.IVA <strong>[numero]</strong> (&quot;ApplyMe&quot;, &quot;noi&quot;). Oggetto: messa a
        disposizione di uno strumento software che estrae un profilo professionale dal CV,
        cerca annunci, propone adattamenti del CV e lettere di presentazione e tiene traccia
        delle candidature. Il contratto si conclude con la creazione dell&apos;account e
        l&apos;accettazione di queste condizioni.
      </p>

      <h2>2. Account</h2>
      <ul>
        <li>Devi avere almeno 18 anni e capacità di agire.</li>
        <li>
          Devi fornire un&apos;email valida e confermarla: gli account non confermati non
          ricevono sessioni.
        </li>
        <li>
          Le credenziali sono personali. Sei responsabile delle attività svolte con il tuo
          account e devi segnalarci subito un accesso non autorizzato.
        </li>
        <li>Un account per persona; la condivisione delle credenziali è vietata.</li>
      </ul>

      <h2>3. Piani, prezzi e pagamenti</h2>
      <ul>
        <li>
          I piani e i prezzi applicabili sono quelli pubblicati su{" "}
          <a href="/prezzi">/prezzi</a> al momento dell&apos;acquisto. I prezzi per i
          consumatori sono comprensivi di IVA; quelli per le aziende sono al netto di IVA.
        </li>
        <li>
          Il <strong>Pass 30 giorni</strong> è un acquisto singolo: non si rinnova
          automaticamente e non richiede disdetta.
        </li>
        <li>
          Il piano <strong>Pro</strong> (mensile o annuale) si rinnova automaticamente salvo
          disdetta; la disdetta si effettua dalle impostazioni dell&apos;account o scrivendo a{" "}
          <a href="mailto:assistenza@example.com">assistenza@example.com</a> e ha effetto dalla
          scadenza del periodo in corso. Non sono previsti rimborsi per periodi già fruiti,
          fatti salvi i diritti inderogabili del consumatore.
        </li>
        <li>
          I pagamenti sono elaborati da un fornitore di pagamenti terzo; non conserviamo i dati
          della carta. Se un addebito fallisce possiamo sospendere le funzioni a pagamento
          dopo un sollecito via email.
        </li>
        <li>
          Variazioni di prezzo: le comunichiamo con almeno 30 giorni di preavviso e non si
          applicano al periodo già pagato.
        </li>
      </ul>

      <h2>4. Diritto di recesso (consumatori)</h2>
      <p>
        Se sei un consumatore hai diritto di recedere entro 14 giorni dalla conclusione del
        contratto, senza motivazione, scrivendo a{" "}
        <a href="mailto:assistenza@example.com">assistenza@example.com</a>. Se hai chiesto di
        iniziare subito l&apos;erogazione del servizio digitale e hai acconsentito alla
        perdita del recesso, il diritto si estingue al completamento dell&apos;erogazione; in
        caso di recesso entro i termini rimborsiamo il corrispettivo secondo l&apos;art. 57
        del Codice del Consumo, trattenendo l&apos;importo proporzionale al servizio già
        erogato dove previsto.
      </p>

      <h2>5. Uso consentito</h2>
      <p>Ti impegni a non:</p>
      <ul>
        <li>
          caricare CV o dati personali di terzi senza il loro consenso, o documenti falsi,
          alterati, non tuoi;
        </li>
        <li>
          usare il servizio per candidature massive automatizzate verso piattaforme che le
          vietano, o per aggirare CAPTCHA, limiti di velocità e termini di servizio di terzi;
        </li>
        <li>
          estrarre in modo massivo annunci o dati dal servizio, rivenderli o ricostruire un
          database concorrente;
        </li>
        <li>tentare di accedere ad account, aree o dati che non ti appartengono;</li>
        <li>caricare codice malevolo o usare il servizio per molestie e discriminazioni.</li>
      </ul>
      <p>
        Possiamo sospendere o chiudere un account che violi queste regole, dandone
        comunicazione salvo rischio immediato per il servizio o per terzi.
      </p>

      <h2>6. Contenuti generati dall&apos;intelligenza artificiale</h2>
      <p>
        Le proposte di adattamento del CV, le sintesi e le lettere sono generate
        automaticamente e <strong>possono contenere errori</strong>: informazioni inventate,
        competenze non tue, toni inadatti. Restano proposte fino alla tua approvazione e devi
        rileggerle e correggerle prima di usarle.{" "}
        <strong>
          Sei tu il responsabile della veridicità di ciò che invii a un datore di lavoro
        </strong>
        : presentare contenuti non veritieri può avere conseguenze anche gravi sul piano
        contrattuale e deontologico. ApplyMe non invia candidature senza un tuo comando
        esplicito.
      </p>

      <h2>7. Contenuti tuoi e licenza</h2>
      <p>
        CV, documenti, testi e dati che carichi restano tuoi. Ci concedi una licenza limitata,
        non esclusiva e revocabile, al solo fine di erogare il servizio (conservare,
        analizzare, trasformare, mostrare a te i risultati). Non usiamo i tuoi contenuti per
        addestrare modelli e non li pubblichiamo.
      </p>
      <p>
        Il software, il marchio, l&apos;interfaccia e i testi di ApplyMe restano nostri. Non
        puoi copiare, decompilare o ridistribuire il servizio.
      </p>

      <h2>8. Disponibilità e modifiche</h2>
      <p>
        Il servizio è fornito &quot;così com&apos;è&quot; e può cambiare: funzioni possono
        essere aggiunte, modificate o rimosse. Le fonti di annunci sono servizi di terzi e
        possono non essere disponibili, incomplete o cambiare formato; in quel caso lo
        indichiamo nell&apos;interfaccia invece di mostrare risultati inventati. Non
        garantiamo un livello di servizio formale sui piani consumer; per i contratti business
        valgono i termini del contratto sottoscritto.
      </p>

      <h2>9. Limitazione di responsabilità</h2>
      <p>
        Nei limiti consentiti dalla legge non rispondiamo di mancate assunzioni, esiti dei
        colloqui, decisioni dei datori di lavoro, indisponibilità di fonti terze o perdite
        indirette. Restano fermi i diritti inderogabili del consumatore e la responsabilità per
        dolo o colpa grave. Per i piani a pagamento, salvo diverso accordo scritto, la
        responsabilità complessiva è limitata all&apos;importo pagato nei 12 mesi precedenti.
      </p>

      <h2>10. Reclami, legge applicabile e foro</h2>
      <p>
        Scrivici a <a href="mailto:assistenza@example.com">assistenza@example.com</a> prima di
        qualsiasi azione: rispondiamo entro 30 giorni. Si applica la legge italiana. Per i
        consumatori è competente il foro del luogo di residenza o domicilio; per gli altri il
        foro di <strong>[città]</strong>. I consumatori possono rivolgersi a un organismo di
        mediazione/ADR o alla piattaforma europea di risoluzione delle controversie.
      </p>

      <h2>11. Privacy</h2>
      <p>
        Il trattamento dei dati personali è descritto nell&apos;
        <a href="/privacy">informativa privacy</a> e nella <a href="/cookie">cookie policy</a>.
        Le modalità con cui usiamo l&apos;intelligenza artificiale sono in{" "}
        <a href="/ai-act">Trasparenza AI</a>.
      </p>
    </LegalPage>
  );
}
