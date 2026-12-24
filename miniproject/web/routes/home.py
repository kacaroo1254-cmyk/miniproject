from flask import Blueprint, render_template

home = Blueprint("home", __name__)


@home.get("/")
def dashboard() -> str:
    return render_template("multi_rec.html")
