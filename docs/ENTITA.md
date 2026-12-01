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

## Il dispositivo "Nuvola - Famiglia"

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
