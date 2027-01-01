# Entità e attributi

Elenco di ciò che l'integrazione crea. I nomi delle entità seguono il nome del dispositivo, per
esempio `sensor.nuvola_marco_rossi_compiti_oggi`; per il dispositivo Famiglia sono del tipo
`sensor.nuvola_famiglia_bacheca_documenti_non_letti`. Gli esempi di card in
[`examples/lovelace`](../examples/lovelace) mostrano come usarli.

Gli elenchi (`elenco`, `riepilogo`, `materie`...) sono attributi: si leggono nei modelli con
`state_attr('sensor...', 'elenco')` e non vengono salvati nella cronologia di Home Assistant.

## Le entità di ogni figlio

| Entità | Cosa mostra |
|---|---|
| 📚 **Compiti oggi** | Numero di compiti con consegna oggi; l'elenco è nell'attributo `elenco` |
| 🆕 **Compiti assegnati oggi** | Compiti che i docenti hanno **assegnato oggi** (anche se si consegnano più avanti); l'elenco è nell'attributo `elenco` |
| 📚 **Compiti prossimi giorni** | Compiti dei prossimi giorni (vedi sopra); nell'attributo `elenco` ognuno ha data di consegna, materia, testo, docente, data di assegnazione e numero di allegati |
| ⏭ **Prossima consegna** | Quanti compiti ci sono nella prima data dopo oggi; gli attributi hanno `data`, `giorni_mancanti` ed `elenco` |
| 🔔 **Compiti presenti oggi** | Acceso se oggi c'è almeno un compito |
| 📖 **Lezioni di oggi** | Argomenti svolti oggi; `elenco` ha ogni ora (materia, docente, argomento, descrizione, note, allegati, video) e `riepilogo` unisce le ore consecutive con lo stesso argomento ("1ª-2ª") |
| 📖 **Lezioni recenti** | Gli argomenti di oggi e dei 4 giorni precedenti, dal più recente, con `elenco` e `riepilogo` |
| 📝 **Voti per materia** | Le materie con almeno un voto; `elenco` ha tutte le materie con i voti e le date (giudizi o numeri), anche se alla primaria non c'è la media |
| 🗓 **Scadenze e compiti** | Calendario con un evento di tutto il giorno per ogni compito, nel giorno di consegna |
| 📝 **Ultimo voto**, **Numero voti** | Ultimo voto con materia e tipo, e voti registrati; l'attributo `ultimi_voti` ha gli ultimi 10 nell'ordine dell'app |
| 📝 **Media** | Media dei voti che fanno media; compare al primo voto numerico e non c'è alla primaria, dove i voti sono giudizi |
| 🚸 **Assenze**, **Ritardi**, **Uscite anticipate** | Conteggi; **Assenze** ha l'elenco con tipo, data e se è giustificata |
| 🚸 **Assenze non giustificate** | Tutte quelle non giustificate (come nell'app), con l'elenco; l'attributo `da_giustificare` conta quelle che si possono ancora giustificare |
| 🗒 **Note** | Note dei docenti; `elenco` le ha dalla più recente, con data, tipologia (come la chiama la scuola, es. "Nota disciplinare"), materia, docente e descrizione |
| 🎓 **Documenti di scrutinio** | Pagelle e altri documenti di scrutinio pubblicati; `elenco` ha titolo, gruppo (es. "1° QUADRIMESTRE") e spiegazione. Il file si scarica dall'app |
| 🔔 **Notifiche non lette** | Comunicazioni da leggere |
| 📣 **Eventi** | Eventi e circolari; ogni voce dice se viene dalla classe, dalla materia o dall'alunno (`origine`) |
| 📣 **Eventi non letti** | Quelli che non hai ancora aperto su Nuvola |
| 📣 **Adesioni da dare** | Eventi che chiedono un'adesione non ancora espressa e non scaduta |
| 💶 **Pagamenti da pagare** | Quanti sono, totale, prossima scadenza e giorni mancanti, pagamenti **scaduti** e conteggio per stato (da pagare, pagato, esente, rimborso…). Gli esenti e i rimborsi non contano come dovuti |
| 🩺 **Ultimo aggiornamento** | Quando sono stati letti i dati l'ultima volta (diagnostica) |
| 🔔 **Novità** (evento) | Scatta quando compare qualcosa di nuovo: `nuovo_voto`, `nuovo_compito` (assegnato di recente, anche con consegna lontana) `nuovo_evento` (circolare o evento), `nuova_nota` o `nuovo_documento_scrutinio` (es. una pagella). Gli attributi hanno i dati e `testo`, una riga pronta per la notifica |

## Il dispositivo "Nuvola - Famiglia"

Le bacheche della scuola sono dell'account e non di un figlio: i figli nella stessa scuola vedono
gli stessi documenti e lo stesso stato di lettura. Per questo stanno in un dispositivo a parte, che
esiste solo se la scuola usa le bacheche.

| Entità | Cosa mostra |
|---|---|
| 📌 **Bacheca: documenti non letti** | Documenti non ancora aperti (non archiviati), con l'elenco |
| 📌 **Bacheca: adesioni in scadenza** | Documenti che chiedono un'adesione con scadenza non passata. Nuvola non dice se hai già risposto: è un promemoria |
| 📌 **Bacheca: documenti** | Totale dei documenti; l'elenco ha titolo, categoria, numero, date, se è letto, se registra la lettura (`registro_letture`) e l'eventuale adesione |
| 🔔 **Novità bacheche** (evento) | Scatta con `nuovo_documento` quando compare un documento in bacheca; `testo` è il titolo |

I **non letti** e le **adesioni** si contano su **tutti** i documenti della bacheca (si leggono 200
alla volta, fino a 1000), come nell'app. In **Configura** scegli solo quanti documenti recenti
mostrare nell'elenco (da 10 a 200, predefinito 25).

## Gli eventi "Novità"

Le entità **Novità** sono *eventi* di Home Assistant: si usano come trigger delle automazioni, senza
confrontare stati. Esempio in [`examples/automazioni`](../examples/automazioni).

- **Nessuna raffica**: dopo l'installazione, un riavvio o un cambio del numero di giorni dei
  compiti, l'integrazione prende ciò che c'è come riferimento e non avvisa di nulla. Si avvisa solo
  di ciò che compare dopo.
- **Una volta sola**: ciò che è già stato segnalato non scatta di nuovo, neanche se Nuvola per un
  momento non lo restituisce. Lo "già visto" è salvato su disco e sopravvive ai riavvii.
- I voti non hanno un identificativo in Nuvola: un voto è "lo stesso" se hanno uguali data,
  materia, valutazione e tipo: se il docente corregge la descrizione non è un voto nuovo.
- I compiti nuovi si riconoscono da data di consegna, materia e data di assegnazione: se il docente
  corregge solo il testo non è una novità.
- Note e documenti di scrutinio si riconoscono dall'identificativo di Nuvola. Chi aggiorna non
  riceve avvisi per quelli che c'erano già: il primo confronto fa solo da riferimento.

## Allegati (facoltativo)

Spento di default. In **Configura**, con **Scarica gli allegati delle novità**, quando compare
qualcosa di nuovo l'integrazione ne scarica i file e li mette nell'attributo `file` dell'evento
che lo annuncia: un'automazione li può allegare a una notifica o a una mail. Si scaricano solo le
novità, non quello che c'era già.

| Novità | Evento | Cartella |
|---|---|---|
| Evento (avviso di classe, della materia o per l'alunno) | Novità, `nuovo_evento` | `nuvola/<figlio>/eventi/` |
| Compito (schede, esercizi) | Novità, `nuovo_compito` | `nuvola/<figlio>/compiti/` |
| Documento di scrutinio (es. la pagella) | Novità, `nuovo_documento_scrutinio` | `nuvola/<figlio>/scrutinio/` |
| Documento in bacheca (circolare) | Novità bacheche, `nuovo_documento` | `nuvola/bacheca/` |

Alcuni documenti in bacheca registrano chi li apre (`registro_letture: true` nell'evento). Se lo
dice l'elenco dei documenti, questi non si aprono: la novità arriva lo stesso, con `file` vuoto,
e il documento resta da leggere nell'app. Lo stesso vale se l'elenco non lo dice
(`registro_letture: null`). Se invece lo dice solo il dettaglio, il dettaglio è già stato letto,
ma il file non si scarica e l'evento riporta `registro_letture: true`. Per scaricare anche questi
c'è l'opzione **Scarica anche i documenti che registrano la lettura**, sapendo che in Nuvola
potrebbero risultare letti.

- La cartella `nuvola/` è nella cartella media di Home Assistant e si vede anche dal browser
  multimediale (**Media** nella barra laterale). I file contengono dati personali e restano solo
  sul tuo Home Assistant.
- Si cancellano dopo 7 giorni, anche se nel frattempo spegni l'opzione.
- Al primo aggiornamento dopo un riavvio le novità non mandano eventi, quindi non si scarica
  niente.
- I file oltre 25 MB non si scaricano; se un file non scende, la novità arriva lo stesso con
  `file` vuoto.

Esempio di azione che allega i file a una mail (con un servizio di notifica che accetta allegati):

```yaml
actions:
  - action: notify.gmail
    data:
      title: "📢 {{ trigger.to_state.attributes.testo }}"
      message: "Nuovo avviso su Nuvola."
      data:
        attachments: "{{ trigger.to_state.attributes.file | default([]) }}"
```

## Nascondere materie non didattiche

Alcune scuole inseriscono nelle lezioni voci che non sono materie, come "Servizio mensa". Ogni
scuola le chiama a modo suo, quindi **di default non si nasconde nulla**. In **Configura**, alla
voce *Materie da non mostrare nelle lezioni*, scegli tra le materie che compaiono davvero nelle
lezioni dei tuoi figli, oppure scrivi un nome a mano. Il confronto ignora maiuscole, accenti e
spazi. Vale per **Lezioni di oggi** e **Lezioni recenti**; compiti e voti non cambiano.
