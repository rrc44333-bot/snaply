import os
import time
from werkzeug.utils import secure_filename
from flask import Flask, redirect, render_template, request, session,url_for
from database import sign_up
from authlib.integrations.flask_client import OAuth
from api_key import client_id,client_secert
from flask_socketio import SocketIO, emit,join_room,leave_room


app = Flask(__name__)
socketio = SocketIO(app)
oauth=OAuth(app)

google=oauth.register(
    name="google",
    client_id=client_id,
    client_secret=client_secert,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope":"openid profile email"}


)




app.secret_key = os.environ.get('SECRET_KEY', 'dev-only-change-me')

UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024   # 2 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Make sure all tables exist every time the app starts (safe: IF NOT EXISTS).
# Order matters: topics need users, and comments need topics.
sign_up.create_table()
sign_up.create_friends_table()
sign_up.creating_bitching_table()
sign_up.creating_comments_table()


@app.errorhandler(413)
def file_too_large(error):
    return "That file is too big. Please choose an image under 2 MB.", 413


# ------------------------------------------------------------------ login

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # accepts either field name, "email" or "gmail"
        email = (request.form.get('email') or request.form.get('gmail') or '').strip()
        password = request.form.get('password', '')

        user = sign_up.get_user_by_email(email)

        # One message for both cases, so strangers cannot learn which emails exist
        if user is None or not sign_up.verify_password(user[1], password):
            return render_template('login.html',
                                   error="Incorrect email or password",
                                   email=email)

        # Old plain-text password? Upgrade it to a hash now that we know it.
        if not sign_up.is_hashed(user[1]):
            sign_up.set_password(user[0], password)

        session['username'] = user[0]
        return redirect('/homescreen')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')


# ----------------------------------------------------------------- signup

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        email = (request.form.get('email') or request.form.get('gmail') or '').strip()

        if not username or not password or not email:
            return render_template('signup.html', error="All fields are required",
                                   username=username, email=email)

        result = sign_up.insert_user_data(username, password, email)   # called ONCE

        if result == "email_taken":
            return render_template('signup.html', error="Email already exists",
                                   username=username, email=email)
        if result == "username_taken":
            return render_template('signup.html', error="Username already exists",
                                   username=username, email=email)

        session['username'] = username
        return redirect('/homescreen')

    return render_template('signup.html')


# ------------------------------------------------------------- homescreen

@app.route('/homescreen')
def homepage():
    username = session.get('username')
    if username is None:
        return redirect('/')

    user = sign_up.get_user_by_username(username)
    if user is None:                       # account no longer exists
        session.clear()
        return redirect('/')

    return render_template('homescreen.html',
                           username=username,
                           photo=user[3],
                           following_count=sign_up.get_following_count(username),
                           followers_count=sign_up.get_followers_count(username))


@app.route('/upload-photo', methods=['POST'])
def upload_photo():
    username = session.get('username')
    if username is None:
        return redirect('/')

    file = request.files.get('photo')
    if file is None or file.filename == '' or '.' not in file.filename:
        return redirect('/homescreen')

    ext = file.filename.rsplit('.', 1)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return redirect('/homescreen')

    safe_name = secure_filename(username)
    if not safe_name:
        return redirect('/homescreen')

    filename = f"{safe_name}.{ext}"
    file.save(os.path.join(UPLOAD_FOLDER, filename))
    sign_up.update_user_photo(username, 'uploads/' + filename)

    return redirect('/homescreen')


# ------------------------------------------------- search, follow, unfollow

@app.route('/search')
def search():
    username = session.get('username')
    if username is None:
        return redirect('/')

    query = request.args.get('q', '').strip()
    if query == '':
        return render_template('search.html', query='', results=[])

    my_id = sign_up.get_user_id(username)
    if my_id is None:
        session.clear()
        return redirect('/')

    results = sign_up.search_users(query, my_id)
    return render_template('search.html', query=query, results=results)


@app.route('/follow/<int:user_id>', methods=['POST'])
def follow(user_id):
    username = session.get('username')
    if username is None:
        return redirect('/')

    my_id = sign_up.get_user_id(username)
    if my_id is None:
        session.clear()
        return redirect('/')

    if not sign_up.follow_user(my_id, user_id):
        return "You cannot follow that user.", 400

    # go back to the page the button was on, so the search word is kept
    return redirect(request.referrer or '/search')


@app.route('/unfollow/<int:user_id>', methods=['POST'])
def unfollow(user_id):
    username = session.get('username')
    if username is None:
        return redirect('/')

    my_id = sign_up.get_user_id(username)
    if my_id is None:
        session.clear()
        return redirect('/')

    sign_up.unfollow_user(my_id, user_id)
    return redirect(request.referrer or '/search')


@app.route('/following')
def following():
    username = session.get('username')
    if username is None:
        return redirect('/')

    following_users = sign_up.get_following(username)
    return render_template('following.html', following_users=following_users)


@app.route('/followers')
def followers():
    username = session.get('username')
    if username is None:
        return redirect('/')

    follower_users = sign_up.get_followers(username)
    return render_template('followers.html', follower_users=follower_users)


# ------------------------------------------------------ topics and comments

@app.route('/start_bitching', methods=['POST'])

def start_bitching():
    username = session.get('username')
    if username is None:
        return redirect('/')

    topic = request.form.get('bitching_topic', '').strip()
    if topic == '' or len(topic) > 300:
        return redirect('/bitching')

    owner_id = sign_up.get_user_id(username)
    if owner_id is None:
        session.clear()
        return redirect('/')

    sign_up.insert_bitching_topic(owner_id, topic)
    return redirect('/bitching')


@app.route('/bitching')

def bitching():
    username = session.get('username')
    if username is None:
        return redirect('/')

    sign_up.remove_expired_topics()
    topics = sign_up.fetching_bitch_messages()

    return render_template('bitching.html', topics=topics, now=int(time.time()))




@app.route('/topic/<int:topic_id>')

def topic_page(topic_id):
    username = session.get('username')
    if username is None:
        return redirect('/')

    sign_up.remove_expired_topics()

    topic = sign_up.get_topic(topic_id)
    if topic is None:                       # it ended or never existed
        return redirect('/bitching')

    comments = sign_up.get_comments(topic_id)
 
    return render_template('topic.html', topic=topic, comments=comments,
                           now=int(time.time()))


@app.route('/comment/<int:topic_id>', methods=['POST'])
def add_comment(topic_id):
    username = session.get('username')
    if username is None:
        return redirect('/')

    body = request.form.get('comment', '').strip()
    if body == '' or len(body) > 300:
        return redirect(f'/topic/{topic_id}')

    user_id = sign_up.get_user_id(username)
    if user_id is None:
        session.clear()
        return redirect('/')

    sign_up.insert_comment(topic_id, user_id, body)
    return redirect(f'/topic/{topic_id}')






@app.route("/login/google")
def login_google():
    try:
        redirect_uri=url_for("authorize_google",_external=True)
        return google.authorize_redirect(redirect_uri)
    except Exception as e:
        app.logger.error(f"error during logining in :{str(e)}")
        return "error occured during logining in "




@app.route("/authorize/google")
def authorize_google():
    token = google.authorize_access_token()
    user_info = token["userinfo"]
    email = user_info["email"]
    name=user_info["name"]

    session["username"]=name

    sign_up.insert_user_data(name, "123456", email)

    return redirect('/homescreen')



    


@socketio.on('connect')
def on_connect():
    if session.get('username') is None:
        return False                      # refuse logged-out visitors


@socketio.on('join_list')
def on_join_list():
    if session.get('username') is None:
        return
    join_room('topics-list')              # everyone looking at the topics page


@socketio.on('start_topic')
def on_start_topic(data):
    username = session.get('username')
    if username is None:
        return

    text = str(data.get('text', '')).strip()
    if text == '' or len(text) > 300:
        return

    owner_id = sign_up.get_user_id(username)
    if owner_id is None:
        return

    topic_id = sign_up.insert_bitching_topic(owner_id, text)
    topic = sign_up.get_topic(topic_id)
    emit('new_topic', {
        'id': topic_id,
        'username': username,
        'text': text,
        'seconds_left': topic[3] - int(time.time()),
    }, to='topics-list')


@socketio.on('join_topic')
def on_join_topic(data):
    if session.get('username') is None:
        return
    try:
        topic_id = int(data.get('topic_id'))
    except (TypeError, ValueError):
        return

    if sign_up.get_topic(topic_id) is None:      # ended or missing
        emit('topic_ended', {'topic_id': topic_id})
        return
    join_room(f'topic-{topic_id}')


@socketio.on('send_comment')
def on_send_comment(data):
    username = session.get('username')
    if username is None:
        return
    try:
        topic_id = int(data.get('topic_id'))
    except (TypeError, ValueError):
        return

    body = str(data.get('body', '')).strip()
    if body == '' or len(body) > 300:
        return

    user_id = sign_up.get_user_id(username)
    if user_id is None:
        return

    if not sign_up.insert_comment(topic_id, user_id, body):
        emit('topic_ended', {'topic_id': topic_id})
        return

    topic = sign_up.get_topic(topic_id)
    seconds_left = topic[3] - int(time.time())

    # to the people reading this topic
    emit('new_comment', {
        'topic_id': topic_id,
        'username': username,
        'body': body,
        'seconds_left': seconds_left,
    }, to=f'topic-{topic_id}')

    # to the people looking at the list, so the time there grows too
    emit('topic_time', {
        'topic_id': topic_id,
        'seconds_left': seconds_left,
    }, to='topics-list')



if __name__ == '__main__':

    socketio.run(app,debug=True,host='0.0.0.0',port=5001)


 




