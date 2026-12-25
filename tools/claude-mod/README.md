# Lowland Games-mod

Geeft de Claude-app de huisstijl van Lowland Games: eigen kleuren in dag en nacht, zon en golven achter de chat, chatbubbels, en een paneel met de voortgang van The Long Way Out. Commando's: `/voortgang`, `/build` en `/render`. Na een Unreal-build verschijnt een melding.

De mod bewaart niets en past geen instellingen van de app aan. Uitzetten of verwijderen brengt het gewone uiterlijk terug.

    claude plugin marketplace add <deze map>
    claude plugin install lowland-games@lowland

Terugdraaien:

    claude plugin uninstall lowland-games@lowland
    claude plugin marketplace remove lowland

De cijfers in het paneel komen uit `hooks/voortgang.json`, een kopie van `data.json` van de voortgangswidget.
