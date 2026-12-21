import sqlite3


conn=sqlite3.connect("database/users.db")
cursor=conn.cursor()


cursor.execute("""
    select * from users 

""")

c=cursor.fetchall()
for i in c:
    print(i)


    