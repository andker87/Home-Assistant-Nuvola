<p align="center"><img src="icons/icon256.png" width="160" alt="Nuvola per Home Assistant"></p>

# Nuvola per Home Assistant

**I compiti dei tuoi figli, sulla dashboard di casa.**

[![Versione](https://img.shields.io/github/v/release/andker87/Home-Assistant-Nuvola?include_prereleases&label=versione)](https://github.com/andker87/Home-Assistant-Nuvola/releases)
[![HACS](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=andker87&repository=Home-Assistant-Nuvola&category=integration)
[![Validazione](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/validate.yml/badge.svg)](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/validate.yml)
[![Test](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/tests.yml/badge.svg)](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/tests.yml)

Nuvola per Home Assistant collega il **registro elettronico Nuvola** a Home Assistant e porta
compiti, voti, assenze, avvisi e pagamenti di **ogni figlio** direttamente sulla tua dashboard:
da consultare sul telefono, sul tablet o sulla TV di casa, oppure in una notifica.

<!-- Screenshot della dashboard: da aggiungere -->

## 📖 Indice

- [Com'è nata l'idea](#-comè-nata-lidea)
- [Perché questa integrazione (e un grazie)](#-perché-questa-integrazione-e-un-grazie)
- [La storia sincera del progetto](#-la-storia-sincera-del-progetto)
- [Funzioni](#-funzioni)
- [Installazione](#-installazione)
- [Configurazione](#%EF%B8%8F-configurazione)
- [Sulla dashboard](#-sulla-dashboard)
- [Domande frequenti](#-domande-frequenti)
- [Prossimi passi](#-prossimi-passi)
- [Contribuire](#-contribuire)

---

## 🎒 Com'è nata l'idea

Ho due figli alle elementari. La scuola usa **Nuvola** per tutto: comunicazioni, voti e
soprattutto **compiti**.

Ogni sera la scena era la stessa:

- apri Nuvola, fai l'accesso
- scegli il primo figlio
- vai sui compiti, scorri i giorni
- torna indietro, cambia figlio
- ripeti tutto da capo

Tutto questo, tutti i giorni, per sapere una cosa sola: **cosa c'è da fare per domani?**

A casa ho già Home Assistant, con una dashboard in stile smart mirror che consulto da cellulari,
tablet e TV. Mi sembrava assurdo che proprio l'informazione che serve ogni sera fosse chiusa
dentro un portale, dietro un login e un menu a tendina.

Così l'ho portata **sui display di casa**: sempre lì, a colpo d'occhio, senza login e senza
cambiare figlio.

---

## 🔍 Perché questa integrazione (e un grazie)

Non sono stato il primo a pensarci. Prima di partire ho trovato altri progetti della community
che leggono Nuvola, ognuno con un pezzo prezioso. Questo progetto esiste grazie a loro:

- 🙏 **[ha-nuvola-madisoft](https://github.com/Manu-Nat/ha-nuvola-madisoft)** di
  **Manu-Nat**: l'integrazione da cui è partito tutto. Sensori, calendario, gestione di più
  figli e login web vengono da qui.
- 🙏 **[nuvolaMadisoftAPI](https://github.com/Gianlu1107/nuvolaMadisoftAPI)** di
  **Gianluca Morello**: la documentazione delle API di Nuvola e dell'accesso "da app" con il
  rinnovo automatico del token, a cui mi sono ispirato per il login.
- 🙏 **[ha-nuvola](https://github.com/damjj/ha-nuvola)** di **damjj**: l'ispirazione per
  l'accesso degli account SPID/CIE e per le bacheche digitali della scuola, funzioni che
  scriverò per conto mio.

Ognuno ha mostrato una strada diversa. Questo progetto prova a metterle insieme, con un occhio
particolare ai test e agli aggiornamenti regolari, e a farle crescere.

Il codice di partenza di Manu-Nat è distribuito con licenza MIT e ne conservo il copyright nel file
[LICENSE](LICENSE). Per il progetto di Gianluca Morello (anch'esso MIT) ho usato solo la
documentazione. Quello di damjj non dichiara una licenza e non ne ho usato codice. Dettagli in
[NOTICE.md](NOTICE.md).

---

## 🧠 La storia sincera del progetto

Non ho un background da sviluppatore. Come per
[ChronoTask](https://github.com/andker87/Home-Assistant-ChronoTask), anche questa integrazione è
sviluppata **con l'aiuto dell'AI**: io porto il bisogno, le scelte e tante prove sul campo, l'AI
mi aiuta a scrivere il codice.

Questo significa che:

- alcune soluzioni potrebbero non essere le più eleganti
- **chiunque è invitato a leggere e rivedere il codice**
- issue, suggerimenti e pull request sono più che benvenuti

In cambio, ogni modifica passa da **test automatici** (più di 70, con risposte di Nuvola
simulate) e dai controlli ufficiali di Home Assistant e HACS.

---

## 🚀 Funzioni

- 📚 **Compiti di oggi e dei prossimi giorni** (30 di default, da 14 a 90 in **Configura**, così si
  vedono anche i compiti per le vacanze), con materia, descrizione e docente
- ⏭ **Prossima consegna**: la prima data con compiti dopo oggi, con i giorni che mancano; il venerdì
  sera risponde lunedì
- 🔔 **"Compiti presenti oggi"**: un interruttore acceso o spento, comodo per le automazioni
- 🗓 **Calendario "Scadenze e compiti"**: ogni compito diventa un evento
- 📖 **Argomenti delle lezioni**: cosa è stato fatto in classe oggi e nei giorni scorsi, ora per ora
- 📝 **Voti**: ultimo voto (anche i giudizi della primaria) e media, dove i voti sono numerici
- 🚸 **Assenze, ritardi e uscite anticipate**, con l'elenco e quelle ancora da giustificare
- 🗒 **Note** dei docenti e **notifiche non lette**
- 📣 **Eventi e circolari** della classe, con quelli non letti e le **adesioni da dare**
- 📌 **Bacheche della scuola**: documenti non letti e adesioni in scadenza, in un dispositivo **Famiglia** condiviso dai figli
- 💶 **Pagamenti**: da fare, scaduti, esenti e pagati, con importi e scadenze
- 👨‍👩‍👧‍👦 **Fino a 5 figli** con un solo account, ognuno con il suo dispositivo
- 🔐 **Doppio metodo di accesso**: login "da app" con rinnovo automatico, e login web come riserva
- 🔄 Aggiornamento ogni **10 minuti**, oppure subito con il servizio `nuvola.refresh`
- 🔑 **Password scaduta?** Home Assistant ti chiede quella nuova, senza rimuovere l'integrazione

### Le entità di ogni figlio

| Entità | Cosa mostra |
|---|---|
| 📚 **Compiti oggi** | Numero di compiti con consegna oggi; l'elenco è nell'attributo `elenco` |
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
| 🗒 **Note**, **Notifiche non lette** | Note dei docenti e comunicazioni da leggere |
| 📣 **Eventi** | Eventi e circolari; ogni voce dice se viene dalla classe, dalla materia o dall'alunno (`origine`) |
| 📣 **Eventi non letti** | Quelli che non hai ancora aperto su Nuvola |
| 📣 **Adesioni da dare** | Eventi che chiedono un'adesione non ancora espressa e non scaduta |
| 💶 **Pagamenti da pagare** | Quanti sono, totale, prossima scadenza e giorni mancanti, pagamenti **scaduti** e conteggio per stato (da pagare, pagato, esente, rimborso…). Gli esenti e i rimborsi non contano come dovuti |
| 🩺 **Ultimo aggiornamento** | Quando sono stati letti i dati l'ultima volta (diagnostica) |

### Il dispositivo "Nuvola - Famiglia"

Le bacheche della scuola sono dell'account e non di un figlio: i figli nella stessa scuola vedono
gli stessi documenti e lo stesso stato di lettura. Per questo stanno in un dispositivo a parte, che
esiste solo se la scuola usa le bacheche.

| Entità | Cosa mostra |
|---|---|
| 📌 **Bacheca: documenti non letti** | Documenti non ancora aperti (non archiviati), con l'elenco |
| 📌 **Bacheca: adesioni in scadenza** | Documenti che chiedono un'adesione con scadenza non passata. Nuvola non dice se hai già risposto: è un promemoria |
| 📌 **Bacheca: documenti** | Totale dei documenti; l'elenco ha titolo, categoria, numero, date, se è letto e l'eventuale adesione |

I **non letti** e le **adesioni** si contano su **tutti** i documenti della bacheca (si leggono 200
alla volta, fino a 1000), come nell'app. In **Configura** scegli solo quanti documenti recenti
mostrare nell'elenco (da 10 a 200, predefinito 25).

---

## 📦 Installazione

### ✅ Con HACS (consigliata)

[![Apri in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=andker87&repository=Home-Assistant-Nuvola&category=integration)

Il pulsante aggiunge il repository a HACS con un clic. In alternativa:

1. Apri **HACS** → menu ⋮ → **Repository personalizzati**
2. Aggiungi `https://github.com/andker87/Home-Assistant-Nuvola` come **Integrazione**
3. Cerca **Nuvola** e clicca **Scarica**
4. Riavvia Home Assistant

### 🛠️ Installazione manuale

1. Scarica l'[ultima release](https://github.com/andker87/Home-Assistant-Nuvola/releases)
2. Copia la cartella `custom_components/nuvola` in `<config>/custom_components/nuvola`
3. Riavvia Home Assistant

### 🔁 Arrivi da un'altra integrazione Nuvola?

Usa lo stesso dominio (`nuvola`): rimuovi l'altra da HACS, installa questa e riavvia. Le due non
possono convivere.

---

## ⚙️ Configurazione

1. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione**
2. Cerca **Nuvola**
3. Inserisci **username e password** di Nuvola
4. Se l'account ha più figli, scegli quali aggiungere

I figli collegati si possono cambiare in seguito da **Configura** sull'integrazione.

### 🔐 Come avviene l'accesso

L'integrazione prova due strade, in automatico:

1. 📱 **Login "da app"**: lo stesso dell'app ufficiale di Nuvola. L'accesso viene rinnovato ogni
   30 minuti **senza reinserire la password**, quindi Nuvola vede pochissimi login.
2. 🌐 **Login web**: se il primo non funziona, usa il login del sito.

Il metodo che funziona viene **ricordato** e usato per primo le volte successive. Nel log trovi
quale è stato usato: `Accesso a Nuvola riuscito con il login app` oppure `web`.

---

## 🪞 Sulla dashboard

### I compiti di tutti i figli in una card

Sostituisci gli entity ID con i tuoi (li trovi in **Strumenti per sviluppatori → Stati**
cercando "compiti"):

```yaml
type: markdown
content: >
  {% for s in ['sensor.studente_1_compiti_prossimi_giorni',
               'sensor.studente_2_compiti_prossimi_giorni'] %}
  ### {{ state_attr(s, 'friendly_name') | replace(' Compiti prossimi giorni','') }}
  {% set items = state_attr(s, 'elenco') or [] %}
  {% if items | count == 0 %}_Nessun compito_ 🎉{% endif %}
  {% for c in items | sort(attribute='data') %}
  - **{{ as_timestamp(c.data) | timestamp_custom('%a %d/%m') }}** · {{ c.materia }}: {{ c.descrizione }}
  {% endfor %}
  {% endfor %}
```

<details>
<summary><b>🔔 Esempio di automazione: promemoria dei compiti per domani</b></summary>

<br>

Una notifica alle 17 se domani c'è qualcosa da consegnare:

```yaml
alias: Promemoria compiti di domani
triggers:
  - trigger: time
    at: "17:00:00"
actions:
  - variables:
      domani: "{{ (now() + timedelta(days=1)).date() | string }}"
      compiti: >
        {{ (state_attr('sensor.studente_1_compiti_prossimi_giorni', 'elenco') or [])
           | selectattr('data', 'eq', domani) | list }}
  - condition: template
    value_template: "{{ compiti | count > 0 }}"
  - action: notify.notify
    data:
      title: 📚 Compiti per domani
      message: >
        {% for c in compiti %}{{ c.materia }}: {{ c.descrizione }}
        {% endfor %}
```

</details>

---

## 💬 Domande frequenti

<details>
<summary><b>La mia scuola usa SPID/CIE per entrare nel sito. Funziona?</b></summary>

<br>

L'accesso con SPID/CIE non è ancora supportato (è nei [prossimi passi](#-prossimi-passi)). Se però
la scuola ti ha dato anche **username e password** per l'app di Nuvola, il login "da app" potrebbe
funzionare lo stesso: non è garantito, ma vale la pena provare.

</details>

<details>
<summary><b>Ha smesso di funzionare e dice che il login non riesce.</b></summary>

<br>

Nuvola chiede periodicamente di **cambiare la password**. Quando la password salvata non viene più
accettata, l'integrazione smette di ritentare e Home Assistant mostra l'avviso
**"Riautenticazione richiesta"** in **Impostazioni**. Cambia la password sul sito di Nuvola, poi
clicca sull'avviso e inserisci quella nuova: l'integrazione riparte da sola, senza rimuoverla.

</details>

<details>
<summary><b>Non vedo il sensore "Media".</b></summary>

<br>

Alla scuola primaria i voti sono giudizi ("Intermedio", "Avanzato"…) e non fanno media: il
sensore non viene creato. Negli altri casi compare da solo al primo voto numerico, senza
riavviare Home Assistant.

</details>

<details>
<summary><b>Come ricevo un avviso per uno sciopero o una circolare nuova?</b></summary>

<br>

Una notifica quando compare un documento non letto con la parola "sciopero" nel titolo:

```yaml
alias: Avviso sciopero
triggers:
  - trigger: state
    entity_id: sensor.nuvola_famiglia_bacheca_documenti_non_letti
conditions:
  - condition: template
    value_template: >
      {% set docs = state_attr(trigger.entity_id, 'elenco') or [] %}
      {{ 'sciopero' in (docs | map(attribute='titolo') | join(' ') | lower) }}
actions:
  - action: notify.notify
    data:
      title: 📌 Sciopero in bacheca
      message: >
        {% for d in state_attr(trigger.entity_id, 'elenco') if 'sciopero' in d.titolo | lower -%}
        {{ d.titolo }}{{ '\n' if not loop.last }}
        {%- endfor %}
```

Controlla l'ID dell'entità in **Strumenti per sviluppatori → Stati**.

</details>

<details>
<summary><b>Voglio provare le novità prima degli altri.</b></summary>

<br>

In HACS, sull'integrazione, attiva **Mostra versioni beta**: riceverai anche le versioni di prova
(per esempio `0.3.0-beta1`). Se qualcosa non va, segnalalo in una
[issue](https://github.com/andker87/Home-Assistant-Nuvola/issues).

</details>

<details>
<summary><b>Come attivo i log dettagliati?</b></summary>

<br>

In `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.nuvola: debug
```

Password e token non vengono mai scritti nei log, e degli indirizzi compaiono solo host e
percorso. Prima di allegare un log a una segnalazione, **controlla comunque cosa pubblichi**: può
contenere i nomi dei figli.

</details>

### 🔒 Privacy

Le credenziali restano nella configurazione di Home Assistant e vengono inviate solo ai server
di Nuvola (Madisoft). I dati dei figli (nomi, voti, pagamenti) sono **dati personali di
minorenni**: oscurali prima di condividere screenshot o log.

---

## 🔮 Prossimi passi

### In programma

- 🃏 **Card Lovelace** per tablet, telefoni e TV: compiti, lezioni, bacheca e pagamenti
- 🩺 **Diagnostica** scaricabile, con i dati personali oscurati

### Più avanti (servono dati veri con cui provarle)

- 🗓 **Colloqui** (sola lettura): il prossimo colloquio prenotato con data, ora e docente, lo
  storico dei colloqui svolti e un avviso quando si liberano posti prenotabili
- 📝 **Note disciplinari**: elenco e testo
- 🎓 **Documenti di scrutinio**: un avviso quando compare una pagella nuova (si può provare a fine
  quadrimestre)
- 📋 **Questionari**: un avviso quando ce n'è uno da compilare
- 🪪 **Account SPID/CIE**, tramite il cookie di sessione del browser
- 📆 **Voti di altri periodi** (2° quadrimestre, intero anno)
- 🕒 Data di giustifica e annotazioni delle assenze (richiedono una richiesta di dettaglio per voce)
- 🌍 Traduzione in inglese

Ogni scuola usa Nuvola in modo diverso: le funzioni che non si possono provare su dati reali non le
sviluppo alla cieca. Se la tua scuola le usa e vuoi aiutare a provarle, scrivi in una
[issue](https://github.com/andker87/Home-Assistant-Nuvola/issues).

### Valutate ed escluse

- 💳 **Pagare dal carrello** da Home Assistant: è un'operazione finanziaria, non adatta a
  un'integrazione non ufficiale
- ✍️ **Giustificare le assenze**: è un atto formale e un tasto su una dashboard condivisa, magari
  vista dai bambini, è un rischio
- 📎 **Scaricare o aprire gli allegati** dei documenti: richiede l'accesso ai file con il tuo
  account e contengono dati personali
- ✅ **Segnare come letto o archiviare** dai sensori, e aprire il dettaglio di un documento: può
  cambiare lo stato nell'app
- 🕐 **Ore di assenza** (scuole medie e superiori): non sono nei dati che leggiamo
- 📞 **Prenotare o annullare colloqui** da Home Assistant: occupa il posto di un docente, quindi ha
  effetti su altre persone, e un tocco sbagliato su una dashboard condivisa prenota senza volerlo
- 📤 **Caricare materiali verso i docenti**: è l'invio di file personali dal tuo account
- ✍️ **Compilare questionari** da Home Assistant
- 📄 **Modulistica** (autodichiarazioni e moduli): sono documenti da scaricare o compilare, non dati
  per una dashboard
- 📅 **Calendario di Nuvola**: vuoto nella scuola con cui è stato provato e senza dati non è
  verificabile; compiti ed eventi, che di solito contiene, li leggiamo già
- 👨‍👩‍👧 **Un dispositivo "Famiglia" per i pagamenti**: restano per alunno; il dispositivo Famiglia c'è
  solo per ciò che è dell'account

---

## 🤝 Contribuire

Questo progetto è nato da un bisogno di casa e cresce con chi lo usa.

- Segnala bug e problemi nelle [issue](https://github.com/andker87/Home-Assistant-Nuvola/issues)
- Proponi idee e miglioramenti
- Apri una **pull request** se vuoi contribuire

<details>
<summary><b>🧪 Sviluppo e test</b></summary>

<br>

I test usano risposte di Nuvola simulate, quindi non servono credenziali:

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

**Pubblicare una nuova versione**

1. Aggiorna `version` in `custom_components/nuvola/manifest.json`: `1.2.3` per una versione
   stabile, `1.2.3-beta1` per una beta.
2. Scrivi le note in `.github/release-notes/<versione>.md`.
3. Da **Actions → Release → Run workflow** indica la versione. Il workflow rifà i controlli, crea
   il tag e la release; le beta diventano pre-release, visibili in HACS solo a chi ha attivato
   le versioni beta.

</details>

---

> ⚠️ Integrazione **non ufficiale**, non affiliata né approvata da Madisoft S.p.A. "Nuvola" è un
> prodotto di Madisoft. Distribuita con licenza [MIT](LICENSE).
