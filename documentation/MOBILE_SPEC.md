Uděleje aplikaci pro doktora 


- nahoře lišta
- - logo 
  - přihlášený -> logo, nápis "režim vizity", přihlášený doktor
# obrazovka přihlášení
 - normální login/heslo
# obrazovaka pokojů
  - nahoře hledání pacientů (stejné jako na webovce)
  - pacienti - <vyparsovat poslední Pobyt: <JIP|pokoj, ...> z Endokrýza, koukni se na formát dat přes docker (je v base64) 

# obrazovak pacienta - poslení den fdefaultně 
- Jméno, narození (případn2 smrt) (věk)  - Pokoj 
- defaultně má být vyextrahován Plán: <text> z nejnovější Epikrízi (D+<max>) -> z toho 
- ostatní deafultně neotevřené
- možnost editace dnešní pomoc-i talčítka

### Dizajn
- dávej tam stejné logo a stejné barvy
- 

### Testování
- udělej waydroid obraz pro testování (co nejmenší obraz, ať nestahuju něco velkého)
- aby se aplikace rovnou spustila
- github workflow pr generaci apk