# Eight stories for the Solmara demo

Solmara is an invented island country, and so is everyone in it. Each story below fits on one page and needs no other preparation. The links work on a DHIS2 loaded with this project at `http://127.0.0.1:8085`.

**Before you start:** sign in as `admin` with the password `district`, and open the links once so that the apps are loaded.

**With ten minutes,** show story 31, then 34, then 37: one child, one district, one mistake.

| Story | Level | Shows | Minutes |
| --- | --- | --- | --- |
| [31. Nela's first weeks](#31-nelas-first-weeks) | One person | Care records | 3 |
| [32. A record from abroad](#32-a-record-from-abroad) | One person | Care records | 2 |
| [33. The children the ferry missed](#33-the-children-the-ferry-missed) | A facility | Chart, list | 3 |
| [34. Fever after the rains](#34-fever-after-the-rains) | A district | Chart, map, table | 3 |
| [35. The storm](#35-the-storm) | The country | Reporting rates, map | 3 |
| [36. The empty fridge](#36-the-empty-fridge) | A facility | Chart | 2 |
| [37. Too good to be true](#37-too-good-to-be-true) | A district | Charts, data entry | 4 |
| [38. Where to put the next midwife](#38-where-to-put-the-next-midwife) | The country | Map, table | 4 |

The minutes are estimates. Nobody has rehearsed them with an audience.

## 31. Nela's first weeks

**Who:** Elvessa Corgan, her daughter Nela, and midwife Aurela Aldaven. **Question:** who knows about Nela at six weeks old?

**Start:** all visits are already recorded.

1. Open [Elvessa's record](http://127.0.0.1:8085/dhis-web-capture/#/enrollment?enrollmentId=PGjUh6DwNGs&programId=WSGAb5XwJ3Y&teiId=pcWvlKsdFBF&orgUnitId=E8qOXBxsdAI). Four antenatal visits took place at Marindi Community Health Centre. *Previous deliveries* holds the birth of her first daughter, Lina, in 2019.
2. Scroll to **Care at birth**. The birth on 12 March 2026 happened in another place, Marindi District Hospital.
3. Under **Person relationships** Nela is listed as her child. Open [Nela's record](http://127.0.0.1:8085/dhis-web-capture/#/enrollment?enrollmentId=MuxsraxKc9t&programId=IpHINAT79UW&teiId=wdpugMS4Q7N&orgUnitId=E8qOXBxsdAI). Her three vaccine visits start on 23 April.
4. Point at **Birth registration number** in the person profile. The civil registry issued it on 17 March.

**The surprise:** four events and three offices. None of them alone knows the whole story.

**What it shows:** one person's care followed across facilities, with a link to the civil registry. The number is part of the demo data. No live connection to OpenCRVS is running.

**If someone asks:** *Weight gained since birth* in the side panel is the latest weight minus the birth weight, 2,980 g.

**Reset:** nothing changes.

![Nela's record](shots/record-nela.png)

## 32. A record from abroad

**Who:** Favina Peravel and her son Casimo, aged two. **Question:** does he have to start his vaccines again?

**Start:** Casimo was born overseas and arrived with a foreign vaccination card.

1. Open [Casimo's record](http://127.0.0.1:8085/dhis-web-capture/#/enrollment?enrollmentId=wNwMsqVAAiM&programId=IpHINAT79UW&teiId=hm7OjTiJgwF&orgUnitId=E8qOXBxsdAI).
2. Look at the visits from 2023. The comment says that they were copied from his card.
3. Look at 17 February and 17 March 2026. These are the two measles doses he still needed.
4. Compare the date of enrolment with the dates of the first doses. His history is older than his record.

**The surprise:** the card counts. He needs two visits and not a full course.

**What it shows:** DHIS2 can hold care given elsewhere, with its own dates.

**Reset:** nothing changes.

![Casimo's record](shots/record-casimo.png)

## 33. The children the ferry missed

**Who:** nurse Ruvi Skarr on the island of Pyr. **Question:** which children are late, and can one visit reach them?

**Start:** rough seas stopped supplies from January to March 2026.

1. Open the dashboard [Solmara 4](http://127.0.0.1:8085/dhis-web-dashboard/#/ObbeooXUo72). Doses fall for three months.
2. Point at April. One outreach visit brings many children back.
3. Open the list [Waiting for a vaccine](http://127.0.0.1:8085/dhis-web-capture/#/?programId=IpHINAT79UW&orgUnitId=DSaEwu0Erg1&selectedTemplateId=Fribel93Q0O). Nine children did not come.
4. Click a name to open the record and find the visit that was missed.

**The surprise:** the chart says that the island recovered. The list says who did not.

**What it shows:** the same data gives a trend for the manager and a list for the nurse.

**Reset:** nothing changes.

![Children who are still waiting](shots/record-pyr-list.png)

## 34. Fever after the rains

**Who:** nurse Tolva Brak in Talmera and the Marindi district team. **Question:** is this the usual rainy season or something else?

**Start:** the weekly malaria reports are up to date.

1. Open the dashboard [Solmara 2](http://127.0.0.1:8085/dhis-web-dashboard/#/ylZslGNstlG). The district line rises until late March. It does not say where.
2. Look at the map for the week of 23 March. One small commune in the south is red.
3. Find Talmera in the table. It is above the alert level of 2 cases per 1,000 residents for four weeks.
4. Compare the other rows. No other commune reaches the alert level.

**The surprise:** one commune explains almost all of the rise.

**What it shows:** the same weekly figures by district, on a map and by commune.

**Reset:** nothing changes.

![Fever dashboard](shots/fever.png)

## 35. The storm

**Who:** Divella Lovaris, head of health information. **Question:** is a silent facility closed or only late?

**Start:** a cyclone passed on 11 February 2025. The February reports were due on 10 March.

1. Open the dashboard [Solmara 6](http://127.0.0.1:8085/dhis-web-dashboard/#/qzZfbtYLLh7). In five districts about 60% of reports came on time in February.
2. Look at the map. The palest districts are the five in the path of the storm.
3. Look at the lower chart. Blue counts all reports, late ones included. Eastmere, Navaro and Orivale reach 100%.
4. Compare Carrowen and Vestrel, which do not. Five nursing stations were closed: Peira, Boran and Vanindi in Carrowen, Arnek and Vanaro in Vestrel.

**The surprise:** most of the silent facilities were open and could not send a report.

**What it shows:** DHIS2 keeps *late* and *missing* apart. They call for different help.

**Reset:** nothing changes.

![Storm dashboard](shots/storm.png)

## 36. The empty fridge

**Who:** nurse Dyvo Telgren in Fenyr, a station reached on foot. **Question:** when should the order have gone out?

**Start:** the last measles vaccine arrived in September 2025.

1. Open the dashboard [Solmara 5](http://127.0.0.1:8085/dhis-web-dashboard/#/P0GgDmc7Vkm). Start with the blue line. No child is vaccinated in January and February.
2. Follow the green line back. The fridge was already empty at the end of December.
3. Go back to October. Stock falls below the black reorder line at 11 doses, and no order is sent.
4. Point at March. Porters bring a new supply.

**The surprise:** the warning came three months before the vaccinations stopped.

**What it shows:** stock and service figures belong on one chart.

**Reset:** nothing changes.

![Fridge dashboard](shots/fridge.png)

## 37. Too good to be true

**Who:** Corvan Davesse, district health manager in Marindi. **Question:** did Odrena really see 130 new pregnancies in a month?

**Start:** the September 2025 report from Odrena is in the system.

1. Open the dashboard [Solmara 3](http://127.0.0.1:8085/dhis-web-dashboard/#/zTaLwiqnu3N). September stands out for the whole district.
2. Look at the facility chart. One health centre explains it.
3. Look at Odrena month by month. It usually has about 14.
4. Open [the September form](http://127.0.0.1:8085/apps/aggregate-data-entry#/?dataSetId=QX4ZTUbOt3a&orgUnitId=fv5xVN73g6f&periodId=202509). The paper form says 13. Click 130 in the row *ANC 1st visit*, type `13` and press Tab. The cell turns green and *ANC visits total* drops from 158 to 41.
5. Update the charts with the command below. It takes about two minutes, so talk about who should make that phone call. Then reload the dashboard.

```sh
uv run python -m solmara_dhis2.load build analytics
```

**The surprise:** one extra zero moved a whole district.

**What it shows:** from an odd total to one cell on one form, and back. Charts change only after DHIS2 has updated its analytics tables.

**Reset:** type `130` again in the form and run the same command.

![After the correction](shots/correction-dashboard.png)

## 38. Where to put the next midwife

**Who:** Divella Lovaris and three district managers. **Question:** one midwife is available. Which district gets the post?

**Start:** figures for 2025 are complete.

1. Open the dashboard [Solmara 1](http://127.0.0.1:8085/dhis-web-dashboard/#/BFL8Em23OW6). See how far care reaches in each district.
2. Open the dashboard [Solmara 7](http://127.0.0.1:8085/dhis-web-dashboard/#/C1SDvra2apb). Ask the audience to choose before you explain.
3. Make the case for each of the three districts that ask for the post. Among them, Brenholm has the most births for each midwife. Carrowen has the most births. Orivale has the longest trip to a hospital.
4. Ask what each choice leaves unsolved.
5. With time left, open [Solmara 8](http://127.0.0.1:8085/dhis-web-dashboard/#/Wtvcpk0uVbw). It shows beds, power, water and internet, which a midwife needs too.

**The surprise:** the data does not choose.

**What it shows:** births, staff and travel time side by side. The trip is the longest one mapped in the rainy season. Some places, such as Corga in Carrowen, have no mapped route.

**Reset:** nothing changes.

![Midwife dashboard](shots/midwife.png)

![What the facilities have](shots/network.png)
