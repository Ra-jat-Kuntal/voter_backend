import sqlite3
from contextlib import contextmanager
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DB_PATH = "voter_crm.db"


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_and_seed_db():
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS areas (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                level INTEGER NOT NULL,
                parent_id TEXT
            );

            CREATE TABLE IF NOT EXISTS voters (
                id TEXT PRIMARY KEY,
                village_id TEXT NOT NULL,
                gender INTEGER NOT NULL,
                age INTEGER NOT NULL,
                booth INTEGER NOT NULL,
                status INTEGER NOT NULL,
                name TEXT NOT NULL,
                father TEXT NOT NULL,
                mobile TEXT NOT NULL,
                addr TEXT NOT NULL,
                no TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS members (
                email TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                scope TEXT,
                active INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                time TEXT NOT NULL
            );
            """
        )

        # Skip seeding if already populated
        if conn.execute("SELECT COUNT(*) FROM areas").fetchone()[0] > 0:
            return

        districts = [
            "Agra", "Aligarh", "Ambedkar Nagar", "Amethi", "Amroha", "Auraiya",
            "Ayodhya", "Azamgarh", "Baghpat", "Bahraich", "Ballia", "Balrampur",
            "Banda", "Barabanki", "Bareilly", "Basti", "Bhadohi", "Bijnor", "Budaun",
            "Bulandshahr", "Chandauli", "Chitrakoot", "Deoria", "Etah", "Etawah",
            "Farrukhabad", "Fatehpur", "Firozabad", "Gautam Buddha Nagar", "Ghaziabad",
            "Ghazipur", "Gonda", "Gorakhpur", "Hamirpur", "Hapur", "Hardoi", "Hathras",
            "Jalaun", "Jaunpur", "Jhansi", "Kannauj", "Kanpur Dehat", "Kanpur Nagar",
            "Kasganj", "Kaushambi", "Kushinagar", "Lakhimpur Kheri", "Lalitpur",
            "Lucknow", "Maharajganj", "Mahoba", "Mainpuri", "Mathura", "Mau", "Meerut",
            "Mirzapur", "Moradabad", "Muzaffarnagar", "Pilibhit", "Pratapgarh",
            "Prayagraj", "Raebareli", "Rampur", "Saharanpur", "Sambhal",
            "Sant Kabir Nagar", "Shahjahanpur", "Shamli", "Shravasti", "Siddharthnagar",
            "Sitapur", "Sonbhadra", "Sultanpur", "Unnao", "Varanasi",
        ]

        bulandshahr_tree = {
            "Bulandshahr": {"Bulandshahr": ["Chandauk", "Chanderu"]},
            "Khurja": {"Khurja": []},
            "Sikandrabad": {"Sikandrabad": []},
            "Anupshahr": {"Anupshahr": []},
            "Siana": {"Siana": []},
            "Debai": {"Debai": []},
            "Shikarpur": {"Shikarpur": []},
        }

        areas = []
        id_counter = 0

        def mk(name: str, level: int, parent_id: Optional[str]):
            nonlocal id_counter
            id_counter += 1
            node = {"id": f"n{id_counter}", "name": name, "level": level, "parent_id": parent_id}
            areas.append(node)
            return node

        for d in districts:
            d_node = mk(d, 0, None)
            if d == "Bulandshahr":
                for city, tehsils in bulandshahr_tree.items():
                    c_node = mk(city, 1, d_node["id"])
                    for tehsil, villages in tehsils.items():
                        t_node = mk(tehsil, 2, c_node["id"])
                        for v in villages:
                            mk(v, 3, t_node["id"])

        conn.executemany(
            "INSERT INTO areas (id, name, level, parent_id) VALUES (:id, :name, :level, :parent_id)",
            areas,
        )

        m_names = ["Ramesh", "Suresh", "Mahesh", "Rajesh", "Vikram", "Deepak", "Arun", "Sanjay", "Mohit", "Harish"]
        f_names = ["Anita", "Sunita", "Pooja", "Meena", "Kavita", "Seema", "Geeta", "Rekha"]
        l_names = ["Sharma", "Verma", "Yadav", "Singh", "Gupta", "Kushwaha", "Chauhan", "Baghel", "Tomar"]

        seed = 7

        def rnd(n: int) -> int:
            nonlocal seed
            seed = (seed * 9301 + 49297) % 233280
            return int((seed / 233280) * n)

        vn = 100200
        voters = []
        for village in [a for a in areas if a["level"] == 3]:
            k = 25 + rnd(20)
            for _ in range(k):
                ln = l_names[rnd(9)]
                g = rnd(2)
                first_names = f_names if g == 1 else m_names
                voters.append(
                    {
                        "id": f"v{vn}",
                        "village_id": village["id"],
                        "gender": g,
                        "age": 18 + rnd(60),
                        "booth": 1 + rnd(12),
                        "status": 0 if rnd(15) != 0 else 1 + rnd(2),
                        "name": f"{first_names[rnd(len(first_names))]} {ln}",
                        "father": f"{m_names[rnd(10)]} {ln}",
                        "mobile": f"9{rnd(900000000) + 100000000}",
                        "addr": f"House {1 + rnd(200)}, {village['name']}",
                        "no": f"UP/{vn}",
                    }
                )
                vn += 1

        conn.executemany(
            """
            INSERT INTO voters (id, village_id, gender, age, booth, status, name, father, mobile, addr, no)
            VALUES (:id, :village_id, :gender, :age, :booth, :status, :name, :father, :mobile, :addr, :no)
            """,
            voters,
        )

        def find_area_id(name: str, level: int) -> str:
            return next(a["id"] for a in areas if a["name"] == name and a["level"] == level)

        members = [
            ("priya@swaryx.in", "Priya Mehra", "super", None, 1),
            ("anil@swaryx.in", "Anil Kapoor", "admin", find_area_id("Bulandshahr", 0), 1),
            ("sunil@swaryx.in", "Sunil Rawat", "admin", find_area_id("Mathura", 0), 1),
            ("neha@swaryx.in", "Neha Joshi", "admin", find_area_id("Aligarh", 0), 0),
            ("rohit@swaryx.in", "Rohit Verma", "user", find_area_id("Bulandshahr", 2), 1),
            ("kiran@swaryx.in", "Kiran Tomar", "user", find_area_id("Khurja", 2), 1),
        ]
        conn.executemany(
            "INSERT INTO members (email, name, role, scope, active) VALUES (?, ?, ?, ?, ?)",
            members,
        )

        # Insert oldest first so newest has highest id
        seed_logs = [
            ("Priya Mehra added an admin", "2 days ago"),
            ("Anil Kapoor added a user", "Yesterday"),
            ("Rohit Verma added a voter in Rambagh", "Today"),
        ]
        conn.executemany("INSERT INTO logs (text, time) VALUES (?, ?)", seed_logs)


init_and_seed_db()

app = FastAPI(title="Voter CRM Prototype API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Pydantic Schemas ---
class VoterPayload(BaseModel):
    village_id: Optional[str] = None
    gender: int
    age: int
    booth: int
    status: int
    name: str
    father: str
    mobile: str
    addr: str
    no: str = ""
    actor: str = "Admin"


class BulkAreaPayload(BaseModel):
    names: List[str]
    level: int
    parent_id: Optional[str] = None
    actor: str = "Admin"


class MemberPayload(BaseModel):
    name: str
    email: str
    role: str
    scope: str
    actor: str = "Admin"


class TogglePayload(BaseModel):
    actor: str = "Admin"


# --- Helpers ---
def add_log(conn: sqlite3.Connection, text: str):
    conn.execute("INSERT INTO logs (text, time) VALUES (?, ?)", (text, "Just now"))


def fetch_areas_with_counts(conn: sqlite3.Connection):
    area_rows = [dict(r) for r in conn.execute("SELECT * FROM areas").fetchall()]
    area_map = {a["id"]: {**a, "count": 0} for a in area_rows}

    for v in conn.execute("SELECT village_id FROM voters").fetchall():
        cur = v["village_id"]
        while cur and cur in area_map:
            area_map[cur]["count"] += 1
            cur = area_map[cur]["parent_id"]

    return list(area_map.values())


# --- Endpoints ---
@app.get("/")
def health():
    return {"status": "ok"}


@app.get("/api/init")
def get_initial_state():
    with get_db() as conn:
        areas = fetch_areas_with_counts(conn)
        voters = [dict(r) for r in conn.execute("SELECT * FROM voters").fetchall()]
        members = [
            {**dict(r), "active": bool(r["active"])}
            for r in conn.execute("SELECT * FROM members").fetchall()
        ]
        logs = [
            {"text": r["text"], "time": r["time"]}
            for r in conn.execute("SELECT text, time FROM logs ORDER BY id DESC LIMIT 20").fetchall()
        ]
        return {"areas": areas, "voters": voters, "members": members, "logs": logs}


@app.post("/api/voters")
def create_voter(payload: VoterPayload):
    if not payload.village_id:
        raise HTTPException(status_code=400, detail="village_id is required")

    with get_db() as conn:
        village = conn.execute("SELECT name FROM areas WHERE id = ?", (payload.village_id,)).fetchone()
        if not village:
            raise HTTPException(status_code=404, detail="Village not found")

        max_num = 100200
        for r in conn.execute("SELECT id FROM voters").fetchall():
            num = int(r["id"].lstrip("v"))
            if num > max_num:
                max_num = num
        next_num = max_num + 1

        voter_id = f"v{next_num}"
        voter_no = payload.no.strip() or f"UP/{next_num}"

        voter = {
            "id": voter_id,
            "village_id": payload.village_id,
            "gender": payload.gender,
            "age": payload.age,
            "booth": payload.booth,
            "status": payload.status,
            "name": payload.name.strip(),
            "father": payload.father.strip(),
            "mobile": payload.mobile.strip(),
            "addr": payload.addr.strip(),
            "no": voter_no,
        }
        conn.execute(
            """
            INSERT INTO voters (id, village_id, gender, age, booth, status, name, father, mobile, addr, no)
            VALUES (:id, :village_id, :gender, :age, :booth, :status, :name, :father, :mobile, :addr, :no)
            """,
            voter,
        )
        add_log(conn, f"{payload.actor} added a voter in {village['name']}")
        return voter


@app.put("/api/voters/{voter_id}")
def update_voter(voter_id: str, payload: VoterPayload):
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM voters WHERE id = ?", (voter_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Voter not found")

        voter_no = payload.no.strip() or existing["no"]
        conn.execute(
            """
            UPDATE voters
            SET gender = ?, age = ?, booth = ?, status = ?, name = ?, father = ?, mobile = ?, addr = ?, no = ?
            WHERE id = ?
            """,
            (
                payload.gender,
                payload.age,
                payload.booth,
                payload.status,
                payload.name.strip(),
                payload.father.strip(),
                payload.mobile.strip(),
                payload.addr.strip(),
                voter_no,
                voter_id,
            ),
        )
        add_log(conn, f"{payload.actor} updated {payload.name.strip()}")
        updated = dict(conn.execute("SELECT * FROM voters WHERE id = ?", (voter_id,)).fetchone())
        return updated


@app.delete("/api/voters/{voter_id}")
def delete_voter(voter_id: str, actor: str = "Admin"):
    with get_db() as conn:
        existing = conn.execute("SELECT village_id FROM voters WHERE id = ?", (voter_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Voter not found")

        village = conn.execute("SELECT name FROM areas WHERE id = ?", (existing["village_id"],)).fetchone()
        conn.execute("DELETE FROM voters WHERE id = ?", (voter_id,))
        add_log(conn, f"{actor} deleted a voter in {village['name'] if village else ''}")
        return {"ok": True}


@app.post("/api/areas/bulk")
def create_areas_bulk(payload: BulkAreaPayload):
    level_names = ["district", "city", "tehsil", "village"]
    with get_db() as conn:
        if payload.parent_id is None:
            rows = conn.execute("SELECT name FROM areas WHERE parent_id IS NULL").fetchall()
        else:
            rows = conn.execute("SELECT name FROM areas WHERE parent_id = ?", (payload.parent_id,)).fetchall()
        existing = {r["name"].lower() for r in rows}

        max_id = 0
        for r in conn.execute("SELECT id FROM areas").fetchall():
            num = int(r["id"].lstrip("n"))
            if num > max_id:
                max_id = num

        created = []
        for raw in payload.names:
            name = raw.strip()
            if not name or name.lower() in existing:
                continue
            max_id += 1
            node = {
                "id": f"n{max_id}",
                "name": name,
                "level": payload.level,
                "parent_id": payload.parent_id,
                "count": 0,
            }
            conn.execute(
                "INSERT INTO areas (id, name, level, parent_id) VALUES (:id, :name, :level, :parent_id)",
                node,
            )
            existing.add(name.lower())
            created.append(node)

        if created:
            lvl_label = level_names[payload.level] if 0 <= payload.level < 4 else "area"
            add_log(conn, f"{payload.actor} added {len(created)} {lvl_label} entries")

        return {"created": created}


@app.post("/api/members")
def create_member(payload: MemberPayload):
    with get_db() as conn:
        exists = conn.execute("SELECT 1 FROM members WHERE email = ?", (payload.email.strip(),)).fetchone()
        if exists:
            raise HTTPException(status_code=400, detail="Email already exists")

        member = {
            "name": payload.name.strip(),
            "email": payload.email.strip(),
            "role": payload.role,
            "scope": payload.scope,
            "active": 1,
        }
        conn.execute(
            "INSERT INTO members (email, name, role, scope, active) VALUES (:email, :name, :role, :scope, :active)",
            member,
        )
        add_log(conn, f"{payload.actor} added {member['name']}")
        return {**member, "active": True}


@app.patch("/api/members/{email}/toggle")
def toggle_member(email: str, payload: TogglePayload):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Member not found")

        next_active = 0 if row["active"] else 1
        conn.execute("UPDATE members SET active = ? WHERE email = ?", (next_active, email))
        add_log(conn, f"{payload.actor} {'enabled' if next_active else 'disabled'} {row['name']}")
        return {"email": email, "active": bool(next_active)}