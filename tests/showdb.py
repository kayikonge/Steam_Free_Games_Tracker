#python -m tests.showdb
from tracker.database import get_all_giveaways

for g in get_all_giveaways():
    print(g["title"], "|", g["offer_category"], "|", g["worth"], "|", g["end_date"])





# cmd para ver basedato
# python -c "import sqlite3; con=sqlite3.connect('data/steam_tracker.db'); [print(r) for r in con.execute('SELECT title, notification_status FROM giveaways')]; con.close()"





#cmd para ver game modo de envio
#python -c "import sqlite3; con=sqlite3.connect('data/steam_tracker.db'); [print(r) for r in con.execute('SELECT title, notification_status FROM giveaways')]; con.close()"     




#cmd para convertir PENDING
"""
@'
import sqlite3
con = sqlite3.connect("data/steam_tracker.db")
con.execute("DELETE FROM giveaways")
con.commit()
con.close()
print("Deleted")
'@ | python -

"""


"""
@'
from tracker.database import get_all_giveaways

games = get_all_giveaways()
print(f"\nhay {len(games)} game：\n" + "-" * 85)

for i, g in enumerate(games, start=1):
    print(f"{i:02d}. [{g['notification_status']}] {g['title']} | valor: {g['worth']} | categoria: {g['offer_category']}")
    print(f"    link: {g['url']}")
'@ | python

"""