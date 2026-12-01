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
| Bacheche | Documenti non letti e adesioni in scadenza, dispositivo **Famiglia**, scoperta automatica |
| Pagamenti | Da pagare, scaduti, esenti, conteggio per stato |
| Accesso | Login da app con rinnovo, login web come ripiego, password scaduta gestita da Home Assistant |
| Qualità | CI (hassfest, HACS, ruff), test su dati simulati, esempi di card verificati |

---

## 🔜 Prossime

### 📣 Eventi di Home Assistant per le novità
Oggi per sapere che è arrivato qualcosa bisogna confrontare lo stato di un sensore. Meglio
**entità evento** che scattano quando compare un nuovo voto, un nuovo compito assegnato, un nuovo
documento in bacheca o una nuova circolare: pronte per notifiche e automazioni senza modelli.

### 🆕 Compiti assegnati oggi
Un sensore con i compiti **assegnati oggi** (anche se si consegnano più avanti), per la domanda
"che compiti ci hanno dato oggi?". I dati ci sono già (`assegnato_il`).

### 🙈 Nascondere materie non didattiche
Un'opzione per escludere dalle lezioni voci come "Servizio mensa", scelta dall'utente perché ogni
scuola le chiama a modo suo.

### 🗓 Eventi con una data nel calendario
Uscite e attività (non le circolari) accanto ai compiti nel calendario di Home Assistant. Serve
prima sapere quali tipi di evento esistono oltre a "Circolare".

### 🛟 Ripiego se Madisoft cambia la richiesta per intervalli
Compiti e lezioni usano la richiesta per intervalli di date del portale. Se cambiasse, si tornerebbe
automaticamente alla richiesta per giorno singolo: più lenta, ma funzionante.

### 🩺 Diagnostica scaricabile
Un file per le segnalazioni di errore con **tutti i dati personali oscurati**.

### 🌍 Traduzione in inglese
L'integrazione è in italiano perché Nuvola è usato nelle scuole italiane. Un'eventuale traduzione
arriverà quando ci sarà una richiesta.

---

## 🪪 Accesso con SPID/CIE

Alcune scuole permettono l'accesso al sito solo con SPID o CIE. Oggi l'integrazione richiede
**username e password** di Nuvola (spesso la scuola le dà anche a chi entra con SPID, per l'app).

**Come potrebbe funzionare**
1. Si fa il login con SPID nel browser, come sempre.
2. Si copia il cookie di sessione `nuvola` dagli strumenti per sviluppatori del browser.
3. Lo si incolla nella configurazione: l'integrazione lo scambia con un accesso all'API.

**Limiti, da dire chiaramente**
- Il cookie è una credenziale **equivalente a una sessione già aperta**: va trattato come una
  password e non condiviso.
- **Scade** con la sessione web: ogni tanto l'accesso va rifatto, e Home Assistant dovrà chiederlo
  con l'avviso di riautenticazione.
- Non può essere un login automatico: l'identità digitale richiede la persona.

Priorità media: ha senso se c'è chi ne ha davvero bisogno e può aiutare a provarlo. 🧪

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
| Scaricare o aprire gli allegati | Richiede l'accesso ai file con il proprio account, e contengono dati personali |
| Segnare come letto, archiviare, aprire il dettaglio di un documento | Può cambiare lo stato nell'app |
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
