"""Texts of the reports in English, Swedish and Dutch.

No Home Assistant code here: ha_report.py also runs stand-alone. Status texts
of the charger ("Done", "FAULT: ...") are not translated, code depends on them.
"""

from __future__ import annotations

from typing import Any

LANGUAGES = ("en", "sv", "nl")

# key -> (English, Swedish, Dutch)
TEXTS: dict[str, tuple[str, str, str]] = {
    # ------------------------------------------------------------- phases
    "phase.Charging": ("charge phase", "laddfasen", "laadfase"),
    "phase.Discharging": ("discharge phase", "urladdningsfasen", "ontlaadfase"),
    "phase.Paused": ("rest phase", "vilofasen", "rustfase"),
    # -------------------------------------------------- why the test ended
    "time.intro": (
        "**Time protection**: the charger ends a phase as soon as the elapsed time reaches the time limit that was "
        "set, while the normal end criterion of that phase has not been met yet.",
        "**Time protection**: laddaren avbryter en fas så fort den förflutna tiden når den inställda tidsgränsen, "
        "fast fasens normala slutvillkor ännu inte är uppfyllt.",
        "**Time protection**: de lader breekt een fase af zodra de verstreken tijd de ingestelde "
        "tijdslimiet bereikt, terwijl het normale eindcriterium van die fase nog niet gehaald is.",
    ),
    "time.reached": (
        "Time limit reached: the {phase} took {dur}, the limit in the HA program is {limit} min.",
        "Tidsgränsen nådd: {phase} tog {dur}, gränsen i HA-programmet är {limit} min.",
        "Tijdslimiet bereikt: {phase} duurde {dur}, limiet in het HA-programma {limit} min.",
    ),
    "time.reached_slot": (
        "Time limit reached: the {phase} took {dur}. The HA program sends time limit 0 (off), so this limit "
        "(≈ {guess} min) came from the charger's own slot setting (program started on the charger, or set there).",
        "Tidsgränsen nådd: {phase} tog {dur}. HA-programmet skickar tidsgräns 0 (av), så den här gränsen "
        "(≈ {guess} min) kom från laddarens egen inställning för facket (programmet startades på laddaren, eller "
        "gränsen ställdes in där).",
        "Tijdslimiet bereikt: {phase} duurde {dur}. Het HA-programma stuurt "
        "tijdslimiet 0 (uit), dus deze limiet (≈ {guess} min) kwam uit de slot-instelling "
        "van de lader zelf (programma op de lader gestart, of daar ingesteld).",
    ),
    "time.fix": (
        "**What to do:** switch the time limit on the charger off or make it generous (e.g. 1.5× the expected charge "
        "time), or start the program from HA (which sends the limit along).",
        "**Åtgärd:** stäng av tidsgränsen på laddaren eller sätt den rymligt (t.ex. 1,5× den förväntade laddtiden), "
        "eller starta programmet från HA (som skickar med gränsen).",
        "**Oplossing:** zet de tijdslimiet op de lader uit of ruim (bv. 1,5× de verwachte laadtijd), "
        "of start het programma via HA (stuurt de limiet mee).",
    ),
    "vchg.reached_cc": (
        "Charge voltage reached: {v} after {dur} (CC phase at {a} A, {mah} mAh charged).",
        "Laddspänningen nådd: {v} efter {dur} (CC-fas med {a} A, {mah} mAh laddat).",
        "Laadspanning bereikt: {v} na {dur} (CC-fase op {a} A, {mah} mAh geladen).",
    ),
    "vchg.reached": (
        "Charge voltage {v} reached after {dur}.",
        "Laddspänningen {v} nådd efter {dur}.",
        "Laadspanning {v} bereikt na {dur}.",
    ),
    "vchg.missed": (
        "Charge voltage not reached: highest {max} V (target {v}).",
        "Laddspänningen inte nådd: högst {max} V (mål {v}).",
        "Laadspanning niet bereikt: hoogste {max} V (doel {v}).",
    ),
    "iend.missed_cv": (
        "End current not reached: in the CV phase the current has to drop to ≤ {end} mA, it was still {ma} mA "
        "when the charger stopped.",
        "Slutströmmen inte nådd: i CV-fasen måste strömmen sjunka till ≤ {end} mA, vid avbrottet var den "
        "fortfarande {ma} mA.",
        "Eindstroom niet bereikt: de stroom moet in de CV-fase zakken tot "
        "≤ {end} mA, bij de afbreking was die nog {ma} mA.",
    ),
    "iend.missed": (
        "End current not reached: still {ma} mA (must be ≤ {end} mA).",
        "Slutströmmen inte nådd: fortfarande {ma} mA (måste vara ≤ {end} mA).",
        "Eindstroom niet bereikt: nog {ma} mA (moet ≤ {end} mA).",
    ),
    "cv.long": (
        "The CV phase took {dur}. Normally the current drops to the end current within ~30-60 min; a tail of {min} min "
        "points to a raised internal resistance or ageing.",
        "CV-fasen tog {dur}. Normalt sjunker strömmen till slutströmmen inom ~30-60 min; en svans på {min} min tyder "
        "på förhöjd inre resistans eller åldrande.",
        "CV-fase duurde {dur}. Normaal zakt de stroom binnen ~30-60 min naar de eindstroom; een staart van {min} min "
        "wijst op een verhoogde inwendige weerstand of veroudering.",
    ),
    "cv.normal": (
        "The CV phase took {dur}. Normally the current drops to the end current within ~30-60 min; this is not "
        "unusually long.",
        "CV-fasen tog {dur}. Normalt sjunker strömmen till slutströmmen inom ~30-60 min; det här är inte ovanligt "
        "länge.",
        "CV-fase duurde {dur}. Normaal zakt de stroom binnen ~30-60 min naar de eindstroom; dat is niet afwijkend "
        "lang.",
    ),
    "expected.tight": (
        "Expected charge time at {a} A for {rated} mAh: ≈ {need} (CC + ~1 h CV). So the limit was too tight.",
        "Förväntad laddtid med {a} A för {rated} mAh: ≈ {need} (CC + ~1 h CV). Gränsen var alltså för snäv.",
        "Verwachte laadtijd bij {a} A voor {rated} mAh: ≈ {need} (CC + ~1 u CV). De limiet was dus te krap gekozen.",
    ),
    "expected.slow": (
        "Expected charge time at {a} A for {rated} mAh: ≈ {need} (CC + ~1 h CV). The limit was generous enough; the "
        "cell charged more slowly than expected.",
        "Förväntad laddtid med {a} A för {rated} mAh: ≈ {need} (CC + ~1 h CV). Gränsen var tillräckligt rymlig; "
        "cellen laddades långsammare än väntat.",
        "Verwachte laadtijd bij {a} A voor {rated} mAh: ≈ {need} (CC + ~1 u CV). De limiet was ruim genoeg; de cel "
        "laadde trager dan verwacht.",
    ),
    "vdis.missed": (
        "Cut-off voltage not reached: lowest {min} V, cut-off {v}.",
        "Urladdningsgränsen inte nådd: lägst {min} V, gräns {v}.",
        "Ontlaadgrens niet bereikt: laagste {min} V, grens {v}.",
    ),
    "cap.intro": (
        "**Capacity protection**: the charger stops as soon as more mAh has gone into or out of the cell in one phase "
        "than the capacity limit that was set, while the end criterion has not been met yet.",
        "**Capacity protection**: laddaren stoppar så fort det i en fas har gått mer mAh in i eller ut ur cellen än "
        "den inställda kapacitetsgränsen, fast slutvillkoret ännu inte är uppfyllt.",
        "**Capacity protection**: de lader stopt zodra er in één fase meer mAh in/uit de cel is gegaan "
        "dan de ingestelde capaciteitslimiet, terwijl het eindcriterium nog niet gehaald is.",
    ),
    "cap.reached": (
        "Capacity limit reached: {cap} mAh in the {phase} (limit {limit} mAh).",
        "Kapacitetsgränsen nådd: {cap} mAh i {phase} (gräns {limit} mAh).",
        "Capaciteitslimiet bereikt: {cap} mAh in de {phase} (limiet {limit} mAh).",
    ),
    "cap.leak": (
        "{pct}% of the rated {rated} mAh went into the cell without filling it. A healthy cell takes ~105-110% at "
        "most. This points to high self-discharge or an internal (soft) short: the cell uses up the charge current "
        "itself.",
        "{pct} % av de nominella {rated} mAh gick in i cellen utan att den blev full. En frisk cell tar emot högst "
        "~105-110 %. Det tyder på hög självurladdning eller en inre (mjuk) kortslutning: cellen förbrukar själv "
        "laddströmmen.",
        "Er ging {pct}% van de nominale {rated} mAh in de cel zonder dat "
        "die vol raakte. Een gezonde cel neemt hooguit ~105-110% op. Dit wijst op hoge "
        "zelfontlading of een interne (zachte) kortsluiting: de cel verbruikt de laadstroom zelf.",
    ),
    "cap.fix": (
        "**What to do:** do not raise the limit; set this cell aside and measure its voltage after a few days of rest. "
        "If it has dropped clearly, the cell is defective.",
        "**Åtgärd:** höj inte gränsen; lägg undan cellen och mät spänningen efter några dagars vila. Har den sjunkit "
        "tydligt är cellen defekt.",
        "**Oplossing:** niet de limiet verhogen; deze cel apart houden en na een paar dagen rust de "
        "spanning meten. Zakt die duidelijk, dan is de cel defect.",
    ),
    "temp.intro": (
        "**Temperature protection**: the charger stops as soon as the measured temperature reaches the limit that was "
        "set.",
        "**Temperaturskydd**: laddaren stoppar så fort den uppmätta temperaturen når den inställda gränsen.",
        "**Temperatuurbeveiliging**: de lader stopt zodra de gemeten temperatuur de ingestelde grens bereikt.",
    ),
    "temp.reached": (
        "Temperature reached: peak {max} °C (limit {limit} °C), start {start} °C.",
        "Temperaturen nådd: högst {max} °C (gräns {limit} °C), start {start} °C.",
        "Temperatuur bereikt: piek {max} °C (grens {limit} °C), start {start} °C.",
    ),
    "temp.rise_normal": (
        "A rise of {rise} °C at this current is normal; the surroundings may have been warm or the fan off.",
        "En ökning på {rise} °C vid den här strömmen är normal; det kan ha varit varmt i rummet eller så var fläkten "
        "av.",
        "Een stijging van {rise} °C bij deze stroom is normaal; mogelijk was de omgeving warm of de ventilator uit.",
    ),
    "temp.rise_high": (
        "A rise of {rise} °C at this current is a lot; it points to a high internal resistance. Use a lower current or "
        "discard the cell.",
        "En ökning på {rise} °C vid den här strömmen är mycket; det tyder på hög inre resistans. Använd lägre ström "
        "eller kassera cellen.",
        "Een stijging van {rise} °C bij deze stroom is veel; dat wijst op een hoge inwendige weerstand. Gebruik een "
        "lagere stroom of keur de cel af.",
    ),
    "break.intro": (
        "**Connection break**: the charger lost the cell (voltage suddenly ~0 V).",
        "**Connection break**: laddaren tappade kontakten med cellen (spänningen plötsligt ~0 V).",
        "**Connection break**: de lader zag de cel wegvallen (spanning ineens ~0 V).",
    ),
    "break.last": (
        "Last reading: {v} V. The cause is usually contact: the cell moved, dirty contacts or a cell that is too "
        "short. This says nothing about the cell itself.",
        "Senaste mätning: {v} V. Orsaken är oftast kontakten: cellen har rubbats, smutsiga kontakter eller en för "
        "kort cell. Det säger inget om själva cellen.",
        "Laatste meting: {v} V. Oorzaak is meestal contact: "
        "cel verschoven, vuile contacten of een te korte cel. Geen oordeel over de cel zelf.",
    ),
    "fault.other": (
        "**{fault}**: protection of the charger. Check the supply, contacts and polarity; the measurements do not "
        "show a specific cause.",
        "**{fault}**: skydd i laddaren. Kontrollera matning, kontakter och polaritet; mätvärdena visar ingen särskild "
        "orsak.",
        "**{fault}**: beveiliging van de lader. Controleer voeding, contacten en polariteit; "
        "uit de meetwaarden is hier geen specifieke oorzaak af te leiden.",
    ),
    "done.intro": (
        "**Done**: the program ended normally.",
        "**Done**: programmet avslutades normalt.",
        "**Done**: het programma eindigde normaal.",
    ),
    "done.charge_cv": (
        "Charge: {v} reached after {dur}, then CV until the current dropped to ≤ the end current ({end} mA) "
        "(last {ma} mA).",
        "Laddning: {v} nådd efter {dur}, sedan CV tills strömmen sjönk till ≤ slutströmmen ({end} mA) "
        "(senast {ma} mA).",
        "Laden: {v} bereikt na {dur}, daarna CV tot de stroom ≤ eindstroom ({end} mA) zakte (laatst {ma} mA).",
    ),
    "done.charge_dv": (
        "Charge: {mah} mAh, highest {max} V. {chem} cells are normally full when the voltage drops slightly (−dV); "
        "{v} is only an upper limit.",
        "Laddning: {mah} mAh, högst {max} V. {chem}-celler är normalt fulla när spänningen sjunker lite (−dV); "
        "{v} är bara en övre gräns.",
        "Laden: {mah} mAh, hoogste {max} V. {chem}-cellen zijn normaal vol als de spanning iets daalt (−dV); "
        "{v} is alleen een bovengrens.",
    ),
    "dv.missed": (
        "End of charge not detected: the charger had not seen the small voltage drop (−dV) of a full {chem} cell; "
        "highest {max} V, {mah} mAh charged.",
        "Laddningens slut inte upptäckt: laddaren hade inte sett det lilla spänningsfall (−dV) som visar att en "
        "{chem}-cell är full; högst {max} V, {mah} mAh laddat.",
        "Einde van het laden niet herkend: de lader had de kleine spanningsdaling (−dV) van een volle {chem}-cel nog "
        "niet gezien; hoogste {max} V, {mah} mAh geladen.",
    ),
    "cap.leak_dv": (
        "{pct}% of the rated {rated} mAh went into the cell. Possible causes: the charger missed the voltage drop "
        "(−dV), which is easy with a low charge current or an old cell, or the cell has high self-discharge.",
        "{pct} % av de nominella {rated} mAh gick in i cellen. Möjliga orsaker: laddaren missade spänningsfallet "
        "(−dV), vilket lätt händer med låg laddström eller en gammal cell, eller så har cellen hög självurladdning.",
        "Er ging {pct}% van de nominale {rated} mAh in de cel. Mogelijke oorzaken: de lader miste de spanningsdaling "
        "(−dV), wat makkelijk gebeurt bij een lage laadstroom of een oude cel, of de cel heeft een hoge zelfontlading.",
    ),
    "done.discharge": (
        "Discharge: to {min} V (cut-off {v}) in {dur} at {a} A on average → {mah} mAh.",
        "Urladdning: till {min} V (gräns {v}) på {dur} med i snitt {a} A → {mah} mAh.",
        "Ontladen: tot {min} V (grens {v}) in {dur} bij gem. {a} A → {mah} mAh.",
    ),
    "done.tail": (
        "After that the charger held the cell at the cut-off voltage for another {dur} with an ever smaller current; "
        "that gave another {tail} mAh ({pct}% of the total). Cause: discharge end current {end} mA - the phase only "
        "stops once the current drops below it. Set it equal to the discharge current (the default in the SkyRC app): "
        "the phase then stops right at the cut-off and the capacity compares with the datasheet (also measured "
        "without a tail).",
        "Laddaren höll sedan kvar cellen vid urladdningsgränsen i ytterligare {dur} med allt lägre ström; det gav "
        "{tail} mAh till ({pct} % av totalen). Orsak: slutström för urladdning {end} mA - fasen stoppar först när "
        "strömmen går under den. Sätt den lika med urladdningsströmmen (som SkyRC-appen gör som standard), så stoppar "
        "fasen direkt vid gränsen och kapaciteten går att jämföra med databladet (som också mäter utan svans).",
        "De lader hield de cel daarna nog {dur} op de ontlaadgrens met "
        "een steeds kleinere stroom; dat leverde nog {tail} mAh "
        "({pct}% van het totaal). Oorzaak: ontlaad-eindstroom "
        "{end} mA - de fase stopt pas als de stroom daaronder komt. "
        "Zet die gelijk aan de ontlaadstroom (zoals de SkyRC-app standaard doet), dan stopt de "
        "fase direct op de grens en is de capaciteit vergelijkbaar met de datasheet (die meet ook zonder staart).",
    ),
    "stopped": (
        "**{outcome}**: not ended by the charger itself (stopped by hand, safety stop of the ESP or cell removed). "
        "No end criterion was assessed.",
        "**{outcome}**: inte avslutat av laddaren själv (stoppat för hand, nödstopp från ESP:n eller cellen "
        "borttagen). Inget slutvillkor har bedömts.",
        "**{outcome}**: niet door de lader zelf beëindigd (handmatig gestopt, noodstop van de ESP "
        "of batterij verwijderd). Er is geen eindcriterium beoordeeld.",
    ),
    "log": ("Steps: {log}", "Förlopp: {log}", "Verloop: {log}"),
    "log.fault": ("FAULT", "FEL", "FOUT"),
    # ------------------------------------------------------------ verdict
    "v.good": ("Good", "Bra", "Goed"),
    "v.fair": ("Fair", "Godkänd", "Redelijk"),
    "v.warn": ("Weak", "Svag", "Matig"),
    "v.bad": ("Bad / discard", "Dålig / kassera", "Slecht / afkeuren"),
    "v.unk": ("Undetermined", "Obestämt", "Onbepaald"),
    "v.hint": ("Undetermined (points to: {v})", "Obestämt (pekar mot: {v})", "Onbepaald (aanwijzing: {v})"),
    "r.cap_good": (
        "Capacity {mah} mAh = {pct}% of rated: good.",
        "Kapacitet {mah} mAh = {pct} % av märkvärdet: bra.",
        "Capaciteit {mah} mAh = {pct}% van nominaal: goed.",
    ),
    "r.cap_fair": (
        "Capacity {pct}% of rated: slightly aged, still perfectly usable.",
        "Kapacitet {pct} % av märkvärdet: lätt åldrad, fortfarande fullt användbar.",
        "Capaciteit {pct}% van nominaal: licht verouderd, nog prima bruikbaar.",
    ),
    "r.cap_warn": (
        "Capacity {pct}% of rated: clearly aged (below the 80% limit).",
        "Kapacitet {pct} % av märkvärdet: tydligt åldrad (under 80 %-gränsen).",
        "Capaciteit {pct}% van nominaal: duidelijk verouderd (onder de 80%-grens).",
    ),
    "r.cap_bad": (
        "Capacity {pct}% of rated: heavily aged.",
        "Kapacitet {pct} % av märkvärdet: kraftigt åldrad.",
        "Capaciteit {pct}% van nominaal: sterk verouderd.",
    ),
    "r.no_discharge": (
        "No full discharge was measured, so the capacity cannot be judged.",
        "Ingen fullständig urladdning uppmätt, så kapaciteten går inte att bedöma.",
        "Geen volledige ontlading gemeten, dus geen capaciteitsoordeel.",
    ),
    "r.ir": (
        "Internal resistance {ir} mΩ (new {new} mΩ, {ratio}×)",
        "Inre resistans {ir} mΩ (ny {new} mΩ, {ratio}×)",
        "Inwendige weerstand {ir} mΩ (nieuw {new} mΩ, {ratio}×)",
    ),
    "r.ir_high": (
        "{base}: much higher, the cell gets warm under load.",
        "{base}: kraftigt förhöjd, cellen blir varm under belastning.",
        "{base}: sterk verhoogd, de cel wordt warm onder belasting.",
    ),
    "r.ir_noref": (
        "Internal resistance {ir} mΩ (no as-new value set to compare with).",
        "Inre resistans {ir} mΩ (inget värde för ny cell inställt att jämföra med).",
        "Inwendige weerstand {ir} mΩ (geen nieuwwaarde ingesteld om mee te vergelijken).",
    ),
    "r.ir_none": (
        "No valid resistance reading (the charger gave 65535 = no reading).",
        "Ingen giltig resistansmätning (laddaren gav 65535 = ingen mätning).",
        "Geen geldige weerstandsmeting (lader gaf 65535 = geen meting).",
    ),
    "r.good": ("{base}: good.", "{base}: bra.", "{base}: goed."),
    "r.raised": ("{base}: raised.", "{base}: förhöjd.", "{base}: verhoogd."),
    "r.high": ("{base}: high.", "{base}: hög.", "{base}: hoog."),
    "r.normal": ("{base}: normal.", "{base}: normalt.", "{base}: normaal."),
    "r.temp": (
        "Temperature rise {rise} °C: high, fits a raised resistance.",
        "Temperaturökning {rise} °C: hög, stämmer med förhöjd resistans.",
        "Temperatuurstijging {rise} °C: hoog, past bij verhoogde weerstand.",
    ),
    "r.ratio": (
        "Charge/discharge ratio {eff} ({ch}/{dis} mAh): the cell takes in more than it gives back, which points to "
        "self-discharge.",
        "Förhållande laddat/urladdat {eff} ({ch}/{dis} mAh): cellen tar emot mer än den ger tillbaka, vilket tyder på "
        "självurladdning.",
        "Laad/ontlaadverhouding {eff} ({ch}/{dis} mAh): de cel neemt meer op dan ze afgeeft, wijst op zelfontlading.",
    ),
    "r.capprot": (
        "Capacity protection during charging: the cell does not get full, a defect is very likely.",
        "Capacity protection under laddning: cellen blir inte full, stark misstanke om defekt.",
        "Capacity protection tijdens laden: cel raakt niet vol, sterk vermoeden van een defect.",
    ),
    "r.capprot_dv": (
        "Capacity protection during charging: the charger did not see the cell get full (−dV). It may have missed the "
        "voltage drop; charge again with a higher current before judging the cell.",
        "Capacity protection under laddning: laddaren såg inte att cellen blev full (−dV). Den kan ha missat "
        "spänningsfallet; ladda igen med högre ström innan du dömer ut cellen.",
        "Capacity protection tijdens laden: de lader zag niet dat de cel vol raakte (−dV). Mogelijk is de "
        "spanningsdaling gemist; laad opnieuw met een hogere stroom voordat je de cel beoordeelt.",
    ),
    "r.cv": (
        "Long CV tail ({dur}): the current drops slowly, fits ageing.",
        "Lång CV-svans ({dur}): strömmen sjunker långsamt, stämmer med åldrande.",
        "Lange CV-staart ({dur}): stroom zakt traag, past bij veroudering.",
    ),
    "r.irtest": (
        "IR test on the full cell (1 A, 15 s, after 30 min rest): {ir} mΩ",
        "IR-test på full cell (1 A, 15 s, efter 30 min vila): {ir} mΩ",
        "IR-test bij volle cel (1 A, 15 s, na 30 min rust): {ir} mΩ",
    ),
    "r.irtest_ratio": (
        "{base} ({ratio}× datasheet)",
        "{base} ({ratio}× databladet)",
        "{base} ({ratio}× datasheet)",
    ),
    "r.irtest_normal": (
        "{base}: normal for an 18650/21700 (DC measurement).",
        "{base}: normalt för en 18650/21700 (DC-mätning).",
        "{base}: normaal voor een 18650/21700 (DC-meting).",
    ),
    "r.irtest_sag": (
        "{base}: high, the voltage sags a lot under load.",
        "{base}: hög, spänningen faller kraftigt under belastning.",
        "{base}: hoog, cel zakt onder belasting sterk in.",
    ),
    "r.rest": (
        "Voltage after charge {v1} V, after 30 min rest {v2} V (−{drop} mV)",
        "Spänning efter laddning {v1} V, efter 30 min vila {v2} V (−{drop} mV)",
        "Spanning na laden {v1} V, na 30 min rust {v2} V (−{drop} mV)",
    ),
    "r.rest_fast": (
        "{base}: drops back quickly, fits a high resistance or leakage current.",
        "{base}: faller snabbt tillbaka, stämmer med hög resistans eller läckström.",
        "{base}: zakt snel terug, past bij hoge weerstand of lekstroom.",
    ),
    "r.sd": (
        "Self-discharge at storage voltage: {sd} mV in 24 hours",
        "Självurladdning vid lagringsspänning: {sd} mV på 24 timmar",
        "Zelfontlading op opslagspanning: {sd} mV in 24 uur",
    ),
    "r.sd_fair": (
        "{base}: on the high side, measure again after a month.",
        "{base}: i överkant, mät igen om en månad.",
        "{base}: aan de hoge kant, na een maand opnieuw meten.",
    ),
    "r.sd_bad": (
        "{base}: too high, points to leakage in the cell (do not use it any more).",
        "{base}: för hög, tyder på läckström i cellen (använd den inte mer).",
        "{base}: te hoog, wijst op lekstroom in de cel (niet meer gebruiken).",
    ),
    # ------------------------------------------- notes of the test sequence
    "note.capacity": (
        "Capacity protection in step {stage}: more than 1.25x the rated capacity went in without the cell getting "
        "full. Not charged any further.",
        "Capacity protection i steget {stage}: mer än 1,25x den nominella kapaciteten gick in utan att cellen blev "
        "full. Ingen mer laddning.",
        "Capacity protection tijdens {stage}: er ging meer lading in dan "
        "1,25x de nominale capaciteit zonder dat de cel vol raakte. Niet verder geladen.",
    ),
    "note.time": (
        "Time limit reached again after resuming in step {stage}, step counted as done.",
        "Tidsgränsen nåddes igen efter återupptagning i steget {stage}, steget räknas som klart.",
        "Tijdslimiet ook na hervatten bereikt tijdens {stage}, stap als klaar beschouwd.",
    ),
    "not_started": (
        "Stopped (step {stage} not started: {reason})",
        "Stopped (steget {stage} startade inte: {reason})",
        "Stopped (stap {stage} niet gestart: {reason})",
    ),
    # ----------------------------------------------------------- warnings
    "flag.outcome": ("test ended with: {outcome}", "testet slutade med: {outcome}", "test eindigde met: {outcome}"),
    "flag.rise": (
        "temperature rose {rise} °C ({start} °C → {max} °C)",
        "temperaturen steg {rise} °C ({start} °C → {max} °C)",
        "temperatuur steeg {rise} °C ({start} °C → {max} °C)",
    ),
    "flag.peak": (
        "peak temperature {max} °C exceeds {limit} °C",
        "högsta temperaturen {max} °C är över {limit} °C",
        "piektemperatuur {max} °C is hoger dan {limit} °C",
    ),
    "flag.no_ir": (
        "the charger gave no internal-resistance reading (65535)",
        "laddaren gav ingen mätning av inre resistans (65535)",
        "de lader gaf geen meting van de inwendige weerstand (65535)",
    ),
    "flag.ir": (
        "internal resistance reached {ir} mΩ (above {limit} mΩ)",
        "inre resistansen nådde {ir} mΩ (över {limit} mΩ)",
        "inwendige weerstand bereikte {ir} mΩ (boven {limit} mΩ)",
    ),
    "flag.soh": (
        "state of health {soh}% (below 80%)",
        "hälsa (SOH) {soh} % (under 80 %)",
        "conditie (SOH) {soh}% (onder 80%)",
    ),
    # -------------------------------------------------------------- chart
    "chart.vchg": ("charge voltage", "laddspänning", "laadspanning"),
    "chart.iend": ("end current {ma} mA", "slutström {ma} mA", "eindstroom {ma} mA"),
    "chart.v": ("Voltage (V)", "Spänning (V)", "Spanning (V)"),
    "chart.i": ("Current (A, − = discharge)", "Ström (A, − = urladdning)", "Stroom (A, − = ontladen)"),
    "chart.t": ("Time since start (h:mm)", "Tid sedan start (h:mm)", "Tijd sinds start (u:mm)"),
    "chart.charge": ("charge", "laddning", "laden"),
    "chart.discharge": ("discharge", "urladdning", "ontladen"),
    "chart.rest": ("rest", "vila", "rust"),
    "chart.voltage": ("voltage", "spänning", "spanning"),
    "chart.current": ("current", "ström", "stroom"),
    # ------------------------------------------------------- report (.md)
    "md.battery": ("Battery", "Batteri", "Batterij"),
    "md.program": ("Program", "Program", "Programma"),
    "md.channel": ("Channel", "Kanal", "Kanaal"),
    "md.cell": ("Cell", "Cell", "Cel"),
    "md.print": ("print", "märkning", "opdruk"),
    "md.color": ("colour", "färg", "kleur"),
    "md.start": ("Start", "Start", "Start"),
    "md.end": ("End", "Slut", "Einde"),
    "md.result": ("Result", "Resultat", "Resultaat"),
    "md.columns": (
        "Status | SOH | Capacity (mAh) | Charged (mAh) | Discharged (mAh) | Resistance (mΩ, peak) | "
        "Temp (°C, peak) | Cycles",
        "Status | SOH | Kapacitet (mAh) | Laddat (mAh) | Urladdat (mAh) | Resistans (mΩ, topp) | "
        "Temp (°C, topp) | Cykler",
        "Status | SOH | Capaciteit (mAh) | Geladen (mAh) | Ontladen (mAh) | Weerstand (mΩ, piek) | "
        "Temp (°C, piek) | Cycli",
    ),
    "md.pct": ("{v}%", "{v} %", "{v}%"),
    "md.incomplete": ("incomplete discharge", "ofullständig urladdning", "onvolledige ontlading"),
    "md.soh": ("State of Health", "Hälsa (SOH)", "Conditie (SOH)"),
    "md.soh_none": (
        "N/A - no full discharge (lowest {low} V, cut-off {cut} mV)",
        "saknas - ingen fullständig urladdning (lägst {low} V, gräns {cut} mV)",
        "n.v.t. - geen volledige ontlading (laagste {low} V, grens {cut} mV)",
    ),
    "md.soh_calc": (
        "{soh} = {wc}% capacity ({cp}: {dis} of {rated} mAh) + {wr}% resistance ({rp}: {ir} mΩ median vs {new} mΩ "
        "new, 0% at {eol}x)",
        "{soh} = {wc} % kapacitet ({cp}: {dis} av {rated} mAh) + {wr} % resistans ({rp}: {ir} mΩ i median mot {new} mΩ "
        "som ny, 0 % vid {eol}x)",
        "{soh} = {wc}% capaciteit ({cp}: {dis} van {rated} mAh) + {wr}% weerstand ({rp}: {ir} mΩ mediaan tegen {new} "
        "mΩ nieuw, 0% bij {eol}x)",
    ),
    "md.conclusion": ("Conclusion", "Slutsats", "Conclusie"),
    "md.why": ("Why it ended", "Varför det slutade", "Verklaring resultaat"),
    "md.flags": ("Warnings", "Varningar", "Waarschuwingen"),
    "md.none": ("none", "inga", "geen"),
    "md.raw": (
        "Raw data (JSON, read by the dashboard)",
        "Rådata (JSON, läses av dashboarden)",
        "Ruwe data (JSON, gelezen door het dashboard)",
    ),
    "md.chart": ("Voltage and current", "Spänning och ström", "Spanning en stroom"),
    "md.extra": ("Extra measurements", "Extra mätningar", "Extra metingen"),
    "md.extra_columns": ("Measurement | Value", "Mätning | Värde", "Meting | Waarde"),
    "md.ir": ("IR test on the full cell", "IR-test på full cell", "IR-test bij volle cel"),
    "md.v_vol": ("Voltage right after charge", "Spänning direkt efter laddning", "Spanning direct na laden"),
    "md.v_rust": ("Voltage after 30 min rest", "Spänning efter 30 min vila", "Spanning na 30 min rust"),
    "md.v_leeg": (
        "Voltage 30 min after discharge",
        "Spänning 30 min efter urladdning",
        "Spanning 30 min na ontladen",
    ),
    "md.sd": ("Self-discharge in 24 h", "Självurladdning på 24 h", "Zelfontlading in 24 u"),
    "md.sd0": (
        "Storage voltage at the start of the self-discharge test",
        "Lagringsspänning när självurladdningstestet började",
        "Opslagspanning start zelfontladingstest",
    ),
    "rebuilt": (
        "Analysis and chart rebuilt on {stamp} from the HA history; the cut-off voltage is the one of the test itself, "
        "the other program settings in the explanation are those of that moment.",
        "Analys och diagram gjordes om {stamp} från HA-historiken; urladdningsgränsen är testets egen, övriga "
        "programinställningar i förklaringen är de som gällde vid den tidpunkten.",
        "Analyse en grafiek opnieuw opgebouwd op {stamp} uit de HA-geschiedenis; "
        "ontlaadgrens is die van de test zelf, de overige programma-instellingen in de "
        "verklaring zijn die van dat moment.",
    ),
    # --------------------------------------------- programs (key -> name)
    "program.kwaliteit": ("Quality test", "Kvalitetstest", "Kwaliteitstest"),
    "program.capaciteit": ("Capacity test", "Kapacitetstest", "Capaciteitstest"),
    "program.laden": ("Charge", "Laddning", "Laden"),
    "program.ontladen": ("Discharge", "Urladdning", "Ontladen"),
    "program.opslag": ("Storage", "Lagring", "Opslag"),
    "program.cyclus": ("Cycle", "Cykel", "Cyclus"),
    "program.refresh": ("Refresh", "Refresh", "Refresh"),
    "program.ir": ("IR test", "IR-test", "IR-test"),
    # ------------------------------- steps of a test (key -> name in texts)
    "stage.laden1": ("charge 1", "laddning 1", "laden1"),
    "stage.rust1": ("rest 1", "vila 1", "rust1"),
    "stage.ontladen": ("discharge", "urladdning", "ontladen"),
    "stage.rust2": ("rest 2", "vila 2", "rust2"),
    "stage.laden2": ("charge 2", "laddning 2", "laden2"),
    "stage.rust3": ("rest 3", "vila 3", "rust3"),
    "stage.ir": ("IR test", "IR-test", "ir"),
    "stage.opslag": ("storage", "lagring", "opslag"),
    "stage.zo_wacht": ("rest before self-discharge", "vila före självurladdning", "zo_wacht"),
    "stage.zo_meet": ("self-discharge", "självurladdning", "zo_meet"),
    "stage.koelen": ("cooling down", "svalnar", "koelen"),
    "stage.pauze": ("pause", "paus", "pauze"),
    "stage.cd": ("charge + discharge", "laddning + urladdning", "cd"),
    "stage.laden": ("charge", "laddning", "laden"),
    "stage.cyclus": ("cycle", "cykel", "cyclus"),
    "stage.refresh": ("refresh", "refresh", "refresh"),
}  # fmt: skip


def short(language: str | None) -> str:
    """Supported language for a language code; English for all others."""
    code = (language or "").lower().split("-")[0]
    return code if code in LANGUAGES else "en"


def text(language: str | None, key: str, **values: Any) -> str:
    """One text in a language."""
    template = TEXTS[key][LANGUAGES.index(short(language))]
    return template.format(**values) if values else template


def stage_name(language: str | None, stage: str) -> str:
    """Name of a test step; an unknown step as it is."""
    return text(language, f"stage.{stage}") if f"stage.{stage}" in TEXTS else stage


def program_key(name: str) -> str | None:
    """Key of a program from its key or its name in any language."""
    for key, names in TEXTS.items():
        if key.startswith("program.") and name in (key[8:], *names):
            return key[8:]
    return None


def program_name(language: str | None, name: str) -> str:
    """Name of a program in a language; other texts stay as they are."""
    key = program_key(name)
    return text(language, f"program.{key}") if key else name


def note_text(language: str | None, note: str) -> str:
    """Note of the test sequence ("capacity:laden1"); texts saved by an older
    version stay as they are."""
    kind, _, stage = note.partition(":")
    if f"note.{kind}" not in TEXTS:
        return note
    return text(language, f"note.{kind}", stage=stage_name(language, stage))


def log_text(language: str | None, log: str) -> str:
    """Steps of a test ("laden1 10-09 01:00 → FOUT ...") with readable names."""
    parts = []
    for part in log.split(" → "):
        word, _, rest = part.partition(" ")
        word = text(language, "log.fault") if word == "FOUT" else stage_name(language, word)
        parts.append(f"{word} {rest}".strip())
    return " → ".join(parts)


def verdict(language: str | None, code: str, hint: str | None = None) -> str:
    """Label of a verdict code, with the warning sign of an undetermined one."""
    if code == "unk" and hint:
        return text(language, "v.hint", v=text(language, f"v.{hint}").lower())
    return text(language, f"v.{code}")
