import os
import sqlite3
import time
from werkzeug.security import generate_password_hash, check_password_hash

# The database file always sits next to this file,
# no matter which folder the app is started from.
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'users.db')

# Column order used everywhere. A row is read by position:
#   user[0] username, user[1] password, user[2] gmail, user[3] photo, user[4] id
USER_COLUMNS = "username, password, gmail, PHOTO, user_id"

DEFAULT_PHOTO = "uploads/defaultpfp.jpeg"
HASH_PREFIXES = ('scrypt:', 'pbkdf2:')     # how a hashed password starts

TOPIC_LIFETIME = 10 * 60     # a new topic lives for 10 minutes (in seconds)
COMMENT_BONUS = 2 * 60       # every comment adds 2 more minutes to what is left


def connect():
    """Open the database. Foreign keys are only checked if we switch them on."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------------------------------------------------------------- tables

def create_table():
    conn = connect()
    conn.execute('''CREATE TABLE IF NOT EXISTS users
                    (username TEXT UNIQUE NOT NULL,
                     password TEXT NOT NULL,
                     gmail TEXT UNIQUE NOT NULL,
                     PHOTO TEXT,
                     user_id INTEGER PRIMARY KEY AUTOINCREMENT)''')
    conn.commit()
    conn.close()


def create_friends_table():
    conn = connect()
    conn.execute('''CREATE TABLE IF NOT EXISTS followers (
                        follower_id INTEGER,
                        following_id INTEGER,
                        PRIMARY KEY (follower_id, following_id),
                        FOREIGN KEY (follower_id) REFERENCES users(user_id),
                        FOREIGN KEY (following_id) REFERENCES users(user_id),
                        CHECK (follower_id != following_id))''')
    conn.commit()
    conn.close()


def creating_bitching_table():
    conn = connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            expires_at INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            FOREIGN KEY (owner) REFERENCES users(user_id)
        )
    """)
    conn.commit()
    conn.close()


def creating_comments_table():
    conn = connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            body TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (topic_id) REFERENCES topics(id),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    """)
    conn.commit()
    conn.close()


# ------------------------------------------------------------- passwords

def is_hashed(stored):
    return stored.startswith(HASH_PREFIXES)


def verify_password(stored, typed):
    """Works for new hashed passwords and for old plain-text rows."""
    if is_hashed(stored):
        return check_password_hash(stored, typed)
    return stored == typed


def set_password(username, new_password):
    """Save a hashed password. Used to upgrade old plain-text rows."""
    conn = connect()
    conn.execute("UPDATE users SET password = ? WHERE username = ?",
                 (generate_password_hash(new_password), username))
    conn.commit()
    conn.close()


# ----------------------------------------------------------------- users

def insert_user_data(username, password, gmail):
    """Returns "ok", "email_taken" or "username_taken"."""
    conn = connect()
    c = conn.cursor()

    c.execute("SELECT 1 FROM users WHERE gmail = ?", (gmail,))
    if c.fetchone() is not None:
        conn.close()
        return "email_taken"

    c.execute("SELECT 1 FROM users WHERE username = ?", (username,))
    if c.fetchone() is not None:
        conn.close()
        return "username_taken"

    c.execute("INSERT INTO users (username, password, gmail, PHOTO) VALUES (?, ?, ?, ?)",
              (username, generate_password_hash(password), gmail, DEFAULT_PHOTO))
    conn.commit()
    conn.close()
    return "ok"


def get_user_by_email(gmail):
    conn = connect()
    c = conn.cursor()
    c.execute(f"SELECT {USER_COLUMNS} FROM users WHERE gmail = ?", (gmail,))
    row = c.fetchone()
    conn.close()
    return row


def get_user_by_username(username):
    conn = connect()
    c = conn.cursor()
    c.execute(f"SELECT {USER_COLUMNS} FROM users WHERE username = ?", (username,))
    row = c.fetchone()
    conn.close()
    return row


def get_user_id(username):
    conn = connect()
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE username = ?", (username,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None


def update_user_photo(username, photo_path):
    conn = connect()
    conn.execute("UPDATE users SET PHOTO = ? WHERE username = ?", (photo_path, username))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------- search

def search_users(word, my_id):
    """Each row: (username, photo, follower_count, user_id, i_follow_them)."""
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT u.username,
               u.PHOTO,
               (SELECT COUNT(*) FROM followers WHERE following_id = u.user_id),
               u.user_id,
               EXISTS (SELECT 1 FROM followers
                       WHERE follower_id = ? AND following_id = u.user_id)
        FROM users u
        WHERE u.username LIKE ? AND u.user_id != ?
        ORDER BY u.username
        LIMIT 20
    """, (my_id, '%' + word + '%', my_id))
    results = c.fetchall()
    conn.close()
    return results


# --------------------------------------------------------------- follows

def follow_user(follower_id, following_id):
    """True if the follow exists afterwards, False if it was not allowed."""
    if follower_id == following_id:
        return False

    conn = connect()
    c = conn.cursor()
    c.execute("SELECT 1 FROM users WHERE user_id = ?", (following_id,))
    if c.fetchone() is None:
        conn.close()
        return False

    # OR IGNORE: following someone twice does nothing instead of crashing
    c.execute("INSERT OR IGNORE INTO followers (follower_id, following_id) VALUES (?, ?)",
              (follower_id, following_id))
    conn.commit()
    conn.close()
    return True


def unfollow_user(follower_id, following_id):
    conn = connect()
    conn.execute("DELETE FROM followers WHERE follower_id = ? AND following_id = ?",
                 (follower_id, following_id))
    conn.commit()
    conn.close()


def get_following(username):
    """People this user follows: rows of (username, photo)."""
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT u.username, u.PHOTO
        FROM users u
        JOIN followers f ON u.user_id = f.following_id
        WHERE f.follower_id = (SELECT user_id FROM users WHERE username = ?)
        ORDER BY u.username
    """, (username,))
    rows = c.fetchall()
    conn.close()
    return rows


def get_followers(username):
    """People who follow this user: rows of (username, photo, user_id, i_follow_them)."""
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT u.username,
               u.PHOTO,
               u.user_id,
               EXISTS (SELECT 1 FROM followers
                       WHERE follower_id = (SELECT user_id FROM users WHERE username = ?)
                         AND following_id = u.user_id)
        FROM users u
        JOIN followers f ON u.user_id = f.follower_id
        WHERE f.following_id = (SELECT user_id FROM users WHERE username = ?)
        ORDER BY u.username
    """, (username, username))
    rows = c.fetchall()
    conn.close()
    return rows


def get_following_count(username):
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT COUNT(*) FROM followers
        WHERE follower_id = (SELECT user_id FROM users WHERE username = ?)
    """, (username,))
    count = c.fetchone()[0]
    conn.close()
    return count


def get_followers_count(username):
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT COUNT(*) FROM followers
        WHERE following_id = (SELECT user_id FROM users WHERE username = ?)
    """, (username,))
    count = c.fetchone()[0]
    conn.close()
    return count


# ---------------------------------------------------- topics and comments

def insert_bitching_topic(owner_id, message):
    """Saves a new topic that lives for 5 minutes. Returns its id."""
    now = int(time.time())
    conn = connect()
    c = conn.cursor()
    c.execute(
        "INSERT INTO topics (owner, message, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (owner_id, message, now, now + TOPIC_LIFETIME)
    )
    conn.commit()
    topic_id = c.lastrowid
    conn.close()
    return topic_id


def remove_expired_topics():
    """Deletes topics whose time is over, together with their own comments."""
    now = int(time.time())
    conn = connect()
    c = conn.cursor()

    # 1. comments of expired topics first (the children)
    c.execute("""
        DELETE FROM comments
        WHERE topic_id IN (SELECT id FROM topics WHERE expires_at < ?)
    """, (now,))

    # 2. then the expired topics (the parents)
    c.execute("DELETE FROM topics WHERE expires_at < ?", (now,))

    conn.commit()
    conn.close()


def fetching_bitch_messages():
    """Topics that are still alive, newest first.
    Each row: (id, owner_username, message, expires_at)."""
    now = int(time.time())
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT t.id, u.username, t.message, t.expires_at
        FROM topics t
        JOIN users u ON u.user_id = t.owner
        WHERE t.expires_at > ?
        ORDER BY t.created_at DESC
        LIMIT 50
    """, (now,))
    rows = c.fetchall()
    conn.close()
    return rows


def get_topic(topic_id):
    """One live topic: (id, owner_username, message, expires_at), or None."""
    now = int(time.time())
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT t.id, u.username, t.message, t.expires_at
        FROM topics t
        JOIN users u ON u.user_id = t.owner
        WHERE t.id = ? AND t.expires_at > ?
    """, (topic_id, now))
    row = c.fetchone()
    conn.close()
    return row


def get_comments(topic_id):
    """Oldest first. Each row: (username, body, created_at)."""
    conn = connect()
    c = conn.cursor()
    c.execute("""
        SELECT u.username, cm.body, cm.created_at
        FROM comments cm
        JOIN users u ON u.user_id = cm.user_id
        WHERE cm.topic_id = ?
        ORDER BY cm.created_at, cm.id
    """, (topic_id,))
    rows = c.fetchall()
    conn.close()
    return rows


def insert_comment(topic_id, user_id, body):
    """Saves a comment and adds 2 minutes to the time the topic already had.
    Returns True if saved, False if the topic is over or does not exist."""
    now = int(time.time())
    conn = connect()
    c = conn.cursor()

    # expires_at = expires_at + 120 keeps the time it already had.
    # The WHERE makes sure the topic is still alive. One command, so no race.
    c.execute("""
        UPDATE topics
        SET expires_at = expires_at + ?
        WHERE id = ? AND expires_at > ?
    """, (COMMENT_BONUS, topic_id, now))

    if c.rowcount == 0:             # no live topic with this id
        conn.close()
        return False

    c.execute(
        "INSERT INTO comments (topic_id, user_id, body, created_at) VALUES (?, ?, ?, ?)",
        (topic_id, user_id, body, now)
    )
    conn.commit()
    conn.close()
    return True


if __name__ == '__main__':
    create_table()
    create_friends_table()
    creating_bitching_table()
    creating_comments_table()

