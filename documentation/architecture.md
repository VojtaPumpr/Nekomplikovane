# architecture
- zadani ukolu - viz. zadani

- chceme aplikaci pro desktop a pro mobiln9 telefon
- v aplikaci jsou pacienti, doktori a dalsi nemocnicni pracovnici (ti maji omezena prava - jen read)
- pacientovi se nahrajou jeho dokumentu
- pacient si pak drzi vysledky analyzy
- jednoho pacienta si v analyze muze zobrazit vice doktoru
- aplikace ma i zobrazeni na casove ose


1. preproces
- dostaneme dokument v xml
- chceme ho prevest do FHIR formatu a pak s nim v tomto formatu pracovat
- prevod XML -> FHIR (nase xml neni v CDA) takze ho musime napsat sami -> python script?
- nebudeme nic odstranovat
- zkratky, preklepy neresime (zatim)

2. LLM
- posleme dotaz LLM
- vyresit jak presne to udelame
- vystup bude klasifikace a citace z dokumentu
- dokument, ktery pak zobrazime doktorovi (nebude se zobrazovat automaticky, ale doktor musi mit moznost si ho zobrazit), 
tak do tohoto dokumentu se doktor musi umet pres jednotlive citace priklikat presne na mista, kterych se tykaji
  - to nejde udelat pres tagy - lepsi pres odkaz na dokument + zacatek a konec v textu
- pozice nenechavat pocitat LLM
- 

Human-in-the-loop to doplní přirozeně: AI výsledek má status: preliminary. Když ho lékař potvrdí nebo opraví, vznikne nová verze se status: final. K ní patří Provenance, který říká kdo, kdy a proč. FHIR server verze uchovává sám, takže máte audit zdarma.


