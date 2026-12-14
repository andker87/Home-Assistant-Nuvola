# Roadmap

Dove siamo e dove vogliamo arrivare. Le idee nascono da un'analisi, sezione per sezione, dell'app
e del portale di Nuvola, e dalle prove su dati reali.

**Come leggere questa pagina.** Una funzione entra in roadmap solo se abbiamo visto come sono
fatti i dati di Nuvola. Ogni scuola usa Nuvola in modo diverso: ciò che non si può provare su dati
veri non lo sviluppo alla cieca, e lo segno come "serve un tester". Se la tua scuola usa una di
queste sezioni e vuoi aiutare, scrivi in una
[issue](https://github.com/andker87/Home-Assistant-Nuvola/issues): servono solo i **nomi dei
campi** di una risposta, mai i contenuti.

Legenda: ✅ fatto · 🔜 prossima · 🕒 più avanti · 🧪 serve un tester · ❌ esclusa

---

## ✅ Già fatto

| Area | Cosa |
|---|---|
| Compiti | Oggi, fino a 90 giorni avanti (30 di default), **prossima consegna**, calendario, testo completo, data di assegnazione, allegati |
| Lezioni | Argomenti di oggi e degli ultimi 5 giorni, con riepilogo delle ore consecutive |
| Voti | Ultimo voto, ultimi 10, **per materia** (anche giudizi della primaria), media dove numerica |
| Assenze | Elenco con tipo, data e stato; non giustificate e ancora giustificabili |
| Eventi e circolari | Non letti, provenienza, adesioni da dare |
| Lezioni | Opzione per **nascondere materie non didattiche** (es. "Servizio mensa"), scelte tra quelle viste nelle lezioni; di default non si nasconde nulla |
| Novità | **Eventi** di Home Assistant per nuovo voto, compito, evento e documento in bacheca, senza raffiche dopo un riavvio; sensore **Compiti assegnati oggi** |
| Bacheche | Documenti non letti e adesioni in scadenza, dispositivo **Famiglia**, scoperta automatica |
| Pagamenti | Da pagare, scaduti, esenti, conteggio per stato |
| Lingue | Interfaccia di configurazione in italiano e in inglese (i nomi delle entità restano in italiano) |
| Accesso SPID/CIE | Con il cookie del browser, una volta sola, poi rinnovo automatico (in prova) |
| Accesso | Login da app con rinnovo, login web come ripiego, password scaduta gestita da Home Assistant |
| Qualità | CI (hassfest, validazione Marketplace/HACS, ruff), test su dati simulati, esempi di card verificati |

---

## 🔜 Prossime

### 🎒 Cambio di anno scolastico
L'integrazione mostra solo l'**anno in corso**: è una bacheca, non un archivio, e per gli anni
passati c'è l'app di Nuvola. A settembre i sensori ripartono da zero, e va detto nella
documentazione. Da verificare a settembre: se Nuvola assegna a ogni figlio un **id nuovo** per il
nuovo anno, l'integrazione deve ritrovarlo per nome e cognome e aggiornarsi da sola, invece di
fermarsi. 🧪

### 📎 Allegati scaricabili (solo su richiesta)
Nata da una richiesta di chi la usa per ricevere le circolari via mail con il PDF. **Tutto spento di
default**: si attiva in **Configura**, e porta con sé una conservazione dei file breve e
configurabile ("0" per non conservarli), un limite alla dimensione dei file e nomi ripuliti. I
documenti che registrano la lettura (`logAbilitato`) hanno un'opzione separata, spenta. Si fa a
pezzi: **1** allegati degli eventi, **2** circolari e documenti di scrutinio, **3** conservazione e
solo dopo il link in dashboard. Gli allegati dei **compiti** vanno aggiunti quando conosciamo la
richiesta per scaricarli. I file restano sul server di Home Assistant di chi li attiva.

### 🗓 Eventi con una data nel calendario
Uscite e attività (non le circolari) accanto ai compiti nel calendario di Home Assistant. Serve
prima sapere quali tipi di evento esistono oltre a "Circolare".

### 🛟 Ripiego se Madisoft cambia la richiesta per intervalli
Compiti e lezioni usano la richiesta per intervalli di date del portale. Se cambiasse, si tornerebbe
automaticamente alla richiesta per giorno singolo: più lenta, ma funzionante.

### 🩺 Diagnostica scaricabile
Un file per le segnalazioni di errore con **tutti i dati personali oscurati**.

---

## 🪪 Accesso con SPID/CIE — in prova dalla 0.9

Per le scuole che hanno tolto username e password: si copia una volta il cookie `nuvola` dal
browser dopo il login SPID/CIE, l'integrazione lo scambia con un accesso all'API e da lì si rinnova
da sola con il refresh token, come l'app. Il cookie non viene salvato. Se il rinnovo viene
rifiutato, Home Assistant chiede un cookie nuovo con l'avviso di riautenticazione.

Da verificare con l'uso: per quanto tempo il rinnovo continua a funzionare senza rifare il login. 🧪

Non sono previsti l'autenticazione a due fattori (OTP) né l'accesso con più scuole diverse sullo
stesso account.

---

## Sezioni di Nuvola non ancora coperte

| Sezione | Cosa si potrebbe fare | Stato |
|---|---|---|
| **Colloqui** | Prossimo colloquio prenotato (data, ora, docente), storico, avviso sui posti prenotabili. Solo lettura | 🕒 🧪 serve un account con colloqui |
| **Documenti di scrutinio** | Avviso quando compare una pagella | 🕒 🧪 a fine quadrimestre |
| **Questionari** | Avviso quando ce n'è uno da compilare | 🕒 🧪 quando ne arriva uno |
| **Note disciplinari** | Elenco e testo (oggi c'è solo il conteggio) | 🕒 🧪 serve chi ne ha |
| **Assenze, dettaglio** | Data di giustifica e annotazioni, che richiedono una richiesta per ogni voce | 🕒 |
| **Voti di altri periodi** | 2° quadrimestre e intero anno | 🕒 |
| **Voti numerici** (medie e superiori) | Media e voti per materia con i numeri | 🧪 solo documentazione, non provato |
| **Ritardi** | Già contati; mai visti nei dati reali | 🧪 |

---

## ❌ Valutate ed escluse

| Cosa | Perché |
|---|---|
| Pagare dal carrello | È un'operazione finanziaria: non adatta a un'integrazione non ufficiale |
| Giustificare le assenze | È un atto formale; un tasto su una dashboard condivisa, magari vista dai bambini, è un rischio |
| Prenotare o annullare colloqui | Occupa il posto di un docente, quindi ha effetti su altre persone, e un tocco sbagliato prenota senza volerlo |
| Caricare materiali verso i docenti | È l'invio di file personali dal proprio account |
| Compilare questionari | Si fa dall'app |
| Modulistica | Moduli e autodichiarazioni da scaricare o compilare: non sono dati per una dashboard |
| Segnare come letto o archiviare un documento | Cambia lo stato nell'app |
| Aprire il dettaglio di un documento senza averlo chiesto | Può registrare una lettura: solo con l'opzione dedicata dell'idea sugli allegati |
| Ore di assenza | Per le medie e superiori; non sono nei dati che leggiamo |
| Calendario di Nuvola | Vuoto nella scuola con cui è stato provato; compiti ed eventi, che di solito contiene, li leggiamo già |
| Un dispositivo "Famiglia" per i pagamenti | Restano per alunno: il dispositivo Famiglia c'è solo per ciò che è dell'account |

---

## Come contribuire a una voce

1. Apri una [issue](https://github.com/andker87/Home-Assistant-Nuvola/issues) dicendo quale
   funzione ti interessa e di che tipo di scuola si tratta (primaria, medie, superiori).
2. Se serve guardare i dati: apri la sezione dal browser, con F12 → **Rete** → **Fetch/XHR**, e
   copia **solo l'indirizzo** della richiesta, sostituendo i numeri con `{id}`.
3. Non incollare mai password, token, cookie, nomi di alunni o contenuti: i dati sono di minorenni.
