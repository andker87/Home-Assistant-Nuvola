<p align="center"><img src="icons/icon256.png" width="160" alt="Nuvola per Home Assistant"></p>

# Nuvola per Home Assistant

**I compiti dei tuoi figli, sulla dashboard di casa.**

[![Versione](https://img.shields.io/github/v/release/andker87/Home-Assistant-Nuvola?include_prereleases&label=versione)](https://github.com/andker87/Home-Assistant-Nuvola/releases)
[![Marketplace](https://img.shields.io/badge/Marketplace-HACS-41BDF5.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=andker87&repository=Home-Assistant-Nuvola&category=integration)
[![Validazione](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/validate.yml/badge.svg)](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/validate.yml)
[![Test](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/tests.yml/badge.svg)](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/tests.yml)

Nuvola per Home Assistant collega il **registro elettronico Nuvola** a Home Assistant e porta
compiti, voti, assenze, avvisi e pagamenti di **ogni figlio** direttamente sulla tua dashboard:
da consultare sul telefono, sul tablet o sulla TV di casa, oppure in una notifica.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/vetrina-dark.png">
  <img src="docs/img/vetrina-light.png" alt="Esempio di dashboard: compiti, novità, lezioni e voti di due figli (dati inventati)">
</picture>

<sub>Dati inventati. Le card sono negli <a href="examples/lovelace">esempi</a>, pronte da copiare.</sub>

## 📖 Indice

- [Com'è nata l'idea](#-comè-nata-lidea)
- [Cosa ottieni](#-cosa-ottieni)
- [Installazione](#-installazione)
- [Configurazione](#%EF%B8%8F-configurazione)
- [Sulla dashboard](#-sulla-dashboard)
- [Domande frequenti](#-domande-frequenti)
- [Roadmap](#-roadmap)
- [Un grazie](#-un-grazie)
- [Contribuire](#-contribuire)

---

## 🎒 Com'è nata l'idea

Ho due figli alle elementari. La scuola usa **Nuvola** per tutto: comunicazioni, voti e
soprattutto **compiti**. Ogni sera la scena era la stessa: apri Nuvola, fai l'accesso, scegli il
primo figlio, vai sui compiti, torna indietro, cambia figlio, ripeti tutto da capo. Tutto questo,
tutti i giorni, per sapere una cosa sola: **cosa c'è da fare per domani?**

A casa ho già Home Assistant, con una dashboard in stile smart mirror che consulto da cellulari,
tablet e TV. Mi sembrava assurdo che proprio l'informazione che serve ogni sera fosse chiusa dentro
un portale, dietro un login e un menu a tendina. Così l'ho portata **sui display di casa**: sempre
lì, a colpo d'occhio, senza login e senza cambiare figlio.

Non ho un background da sviluppatore. Come per
[ChronoTask](https://github.com/andker87/Home-Assistant-ChronoTask), anche questa integrazione è
sviluppata **con l'aiuto dell'AI**: io porto il bisogno, le scelte e le prove sul campo, l'AI mi
aiuta a scrivere il codice. Per questo **chiunque è invitato a leggerlo e rivederlo**, e ogni
modifica passa da test automatici (quasi 200, su risposte di Nuvola simulate) e dai controlli
ufficiali di Home Assistant e del Marketplace (ex HACS).

---

## 🚀 Cosa ottieni

Per **ogni figlio** (fino a 5 con un solo account) un dispositivo con:

- 📚 **Compiti**: di oggi, **prossima consegna** ("domani", oppure "lunedì") e fino a 90 giorni
  avanti, così anche i compiti per le vacanze, e quelli **assegnati oggi** anche se si consegnano
  più avanti. Con testo completo, docente e allegati
- 📖 **Argomenti delle lezioni**: cosa si è fatto in classe oggi e nei giorni scorsi, con la
  possibilità di nascondere voci non didattiche come "Servizio mensa" (scegli tu quali)
- 📝 **Voti**: ultimo voto, voti **per materia** (anche i giudizi della primaria) e media
- 🚸 **Assenze, ritardi e uscite**, con quelle da giustificare
- 📣 **Eventi e circolari**, con i non letti e le **adesioni da dare**
- 💶 **Pagamenti**: da fare, **scaduti**, esenti
- 🗓 Un **calendario** dei compiti
- 🔔 Un **evento "Novità"** che scatta quando compare un nuovo voto, compito, evento, nota o
  documento di scrutinio, pronto per le notifiche: senza raffiche dopo un riavvio e senza avvisi
  doppi

E un dispositivo **Famiglia**, per ciò che è della scuola e non di un figlio:

- 📌 **Bacheche**: documenti non letti e adesioni in scadenza, come nell'app, e un evento quando
  compare un **nuovo documento**

Tutto si aggiorna ogni **10 minuti** (o subito con il servizio `nuvola.refresh`), con l'accesso
"da app" che si rinnova da solo e, se la password scade, un avviso in Home Assistant per inserire
quella nuova senza rimuovere nulla.

👉 L'elenco completo di entità e attributi è in [`docs/ENTITA.md`](docs/ENTITA.md).

---

## 📦 Installazione

### ✅ Dal Marketplace (consigliata)

Nuvola è nel catalogo ufficiale del Marketplace (ex HACS): si trova cercandola.

1. Apri **Impostazioni → Marketplace** (da Home Assistant **2026.11**) oppure **HACS**
2. Cerca **Nuvola** e clicca **Scarica**
3. Riavvia Home Assistant
4. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Nuvola**

Oppure apri direttamente la pagina dell'integrazione:

[![Apri nel Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=andker87&repository=Home-Assistant-Nuvola&category=integration)

<details>
<summary>Non la trovi nella ricerca?</summary>

<br>

Controlla di avere il Marketplace (o HACS) aggiornato e riprova. In alternativa aggiungila come
**repository personalizzato**: nel Marketplace (o in **HACS** → menu ⋮ → **Repository
personalizzati**, come **Integrazione**) inserisci `https://github.com/andker87/Home-Assistant-Nuvola`,
poi **Scarica** e riavvia.

</details>

Serve Home Assistant **2024.11** o più recente.

### 🛠️ Installazione manuale

1. Scarica l'[ultima release](https://github.com/andker87/Home-Assistant-Nuvola/releases)
2. Copia la cartella `custom_components/nuvola` in `<config>/custom_components/nuvola`
3. Riavvia Home Assistant

### 🔁 Arrivi da un'altra integrazione Nuvola?

Usa lo stesso dominio (`nuvola`): rimuovi l'altra dal Marketplace (o da HACS), installa questa e riavvia. Le due non
possono convivere.

---

## ⚙️ Configurazione

1. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione**
2. Cerca **Nuvola**
3. Inserisci **username e password** di Nuvola
4. Se l'account ha più figli, scegli quali aggiungere

In **Configura** si cambiano i figli collegati e due cose: quanti **giorni di compiti** cercare in
avanti (da 14 a 90, predefinito 30) e quanti **documenti di bacheca** mostrare nell'elenco (da 10 a
200, predefinito 25; i non letti si contano sempre su tutti).

Sempre in **Configura**, se vuoi, puoi far **scaricare gli allegati delle novità** (eventi,
compiti, circolari, documenti di scrutinio; spento di default): vedi
[Allegati](docs/ENTITA.md#allegati-facoltativo).

### 🔐 Come avviene l'accesso

All'inizio scegli come entri in Nuvola: **username e password**, oppure **SPID o CIE** (vedi sotto).

Con username e password l'integrazione prova due strade, in automatico:

1. 📱 **Login "da app"**: lo stesso dell'app ufficiale di Nuvola. L'accesso viene rinnovato ogni
   30 minuti **senza reinserire la password**, quindi Nuvola vede pochissimi login.
2. 🌐 **Login web**: se il primo non funziona, usa il login del sito.

Il metodo che funziona viene **ricordato** e usato per primo le volte successive. Nel log trovi
quale è stato usato: `Accesso a Nuvola riuscito con il login app` oppure `web`.

### 🪪 Accesso con SPID o CIE

Per le scuole che hanno tolto username e password. L'identità digitale richiede te, quindi il
primo accesso si fa dal browser e poi si passa a Home Assistant **una sola volta**:

1. Dal **computer**, entra in Nuvola con SPID o CIE come sempre.
2. Premi **F12** e apri **Applicazione** (Chrome, Edge) oppure **Archiviazione** (Firefox) →
   **Cookie** → `https://nuvola.madisoft.it`.
3. Copia il **valore** del cookie che si chiama `nuvola`.
4. In Home Assistant aggiungi Nuvola, scegli **Con SPID o CIE** e incolla il valore.

Da lì l'integrazione si rinnova da sola. Nuvola non rilascia un token di rinnovo a questo tipo di
accesso, quindi Home Assistant conserva il cookie di sessione (nei dati dell'integrazione, come una
password) e lo usa per rinnovare l'accesso. Se un giorno l'accesso scade, Home Assistant mostra l'avviso
**Riautenticazione richiesta** e ti chiede un cookie nuovo, senza rimuovere nulla.

> ⚠️ Il cookie vale come una password: non incollarlo in chat, forum o segnalazioni.

---

---

## 🪞 Sulla dashboard

Una cartella di **esempi pronti da copiare**, tutti provati: con le card standard di Home Assistant
per chi non vuole installare nulla, e con [Mushroom](https://github.com/piitaya/lovelace-mushroom)
per chi vuole qualcosa di più curato. Più le automazioni: il promemoria dei compiti alle 17, le
notifiche per un nuovo voto, compito o documento, e l'avviso per gli scioperi.

| Standard | Mushroom |
|---|---|
| <img src="docs/img/card/scheda-figlio.png" width="380" alt="Scheda di un figlio con le tessere"> | <img src="docs/img/card/mushroom-famiglia.png" width="380" alt="Tutta la famiglia con Mushroom"> |
| <img src="docs/img/card/novita.png" width="380" alt="Ultime novità"> | <img src="docs/img/card/mushroom.png" width="380" alt="Un figlio con Mushroom"> |

👉 **[`examples/lovelace`](examples/lovelace)**: come usarli è spiegato nel README della cartella.

---

## 💬 Domande frequenti

<details>
<summary><b>La mia scuola usa SPID/CIE per entrare nel sito. Funziona?</b></summary>

<br>

Sì, dalla versione 0.9 (per ora in prova): segui
[Accesso con SPID o CIE](#-accesso-con-spid-o-cie). Se la scuola ti ha dato anche
**username e password** per l'app, puoi usare quelli: è il modo più semplice.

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
<summary><b>Come ricevo un avviso per uno sciopero o per i compiti di domani?</b></summary>

<br>

Con le automazioni pronte in [`examples/automazioni`](examples/automazioni): un promemoria alle 17
se per domani c'è qualcosa da consegnare, e un avviso quando in bacheca compare un documento con
"sciopero" nel titolo.

</details>

<details>
<summary><b>Voglio provare le novità prima degli altri.</b></summary>

<br>

Nel Marketplace (o in HACS), apri **Nuvola** e scarica di nuovo l'integrazione scegliendo una
versione di prova (per esempio `0.3.0-beta1`) al posto di quella stabile. Se qualcosa non va, segnalalo in una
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

## 🔮 Roadmap

Le prossime cose, in breve; il dettaglio è in **[ROADMAP.md](ROADMAP.md)**.

- 🔜 Un **ripiego automatico** se Madisoft cambia la richiesta per intervalli, una **diagnostica
  scaricabile** per le segnalazioni (con i dati personali oscurati) e gli **eventi con una data**
  nel calendario
- 🕒 **Colloqui, pagelle, questionari, note** in sola lettura: servono scuole e dati veri con cui
  provarli. **Cerco tester**, soprattutto per medie e superiori (voti numerici)
- ❌ Tutto ciò che **scrive o paga** (giustificare, prenotare, pagare) è escluso di proposito: i
  motivi sono nella roadmap

---

## 🙏 Un grazie

Questo progetto esiste grazie al lavoro di altri sviluppatori della community, che hanno aperto la
strada con i loro progetti per Nuvola:

- 🙏 **[ha-nuvola-madisoft](https://github.com/Manu-Nat/ha-nuvola-madisoft)** di
  **Manu-Nat**: l'integrazione da cui è partito tutto. Sensori, calendario, gestione di più
  figli e login web vengono da qui.
- 🙏 **[nuvolaMadisoftAPI](https://github.com/Gianlu1107/nuvolaMadisoftAPI)** di
  **Gianluca Morello**: la documentazione delle API di Nuvola e dell'accesso "da app" con il
  rinnovo automatico del token, a cui mi sono ispirato per il login.
- 🙏 **[ha-nuvola](https://github.com/damjj/ha-nuvola)** di **damjj**: l'ispirazione per
  l'accesso degli account SPID/CIE e per le bacheche digitali della scuola.

Il codice di partenza di Manu-Nat è distribuito con licenza MIT e ne conservo il copyright nel file
[LICENSE](LICENSE). Per il progetto di Gianluca Morello (anch'esso MIT) ho usato solo la
documentazione. Quello di damjj non dichiara una licenza e non ne ho usato codice. Dettagli in
[NOTICE.md](NOTICE.md).

---

## 🤝 Contribuire

Questo progetto è nato da un bisogno di casa e cresce con chi lo usa.

- Segnala bug e problemi nelle [issue](https://github.com/andker87/Home-Assistant-Nuvola/issues)
- **Prova una funzione** della [roadmap](ROADMAP.md) se la tua scuola usa quella sezione di Nuvola
- Proponi idee, o una card più bella per [`examples`](examples/lovelace)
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
   il tag e la release; le beta diventano pre-release, installabili dal Marketplace scegliendo
   quella versione.

</details>

---

> ⚠️ Integrazione **non ufficiale**, non affiliata né approvata da Madisoft S.p.A. "Nuvola" è un
> prodotto di Madisoft. Distribuita con licenza [MIT](LICENSE).
