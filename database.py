import sqlite3
import json

class Database:
    def __init__(self, db_name="teams.db"):
        self.db_name = db_name
        self.init_db()

    def get_connection(self):
        return sqlite3.connect(self.db_name)

    def init_db(self):
        with self.get_connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS teams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    team_name TEXT UNIQUE NOT NULL,
                    players TEXT NOT NULL,
                    captain_id INTEGER NOT NULL,
                    region TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS scrims (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    team_name TEXT NOT NULL,
                    captain_id INTEGER NOT NULL,
                    region TEXT NOT NULL,
                    scrim_date TEXT NOT NULL,
                    scrim_time TEXT NOT NULL,
                    requirement_type TEXT NOT NULL, -- 'games' or 'time'
                    requirement_value TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()

    def add_team(self, team_name, region, players, captain_id):
        try:
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO teams (team_name, region, players, captain_id) VALUES (?, ?, ?, ?)",
                    (team_name, region, json.dumps(players), captain_id)
                )
                conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def add_scrim(self, team_name, captain_id, regions, date, time, req_type, req_value):
        with self.get_connection() as conn:
            conn.execute("""
                INSERT INTO scrims (
                team_name, captain_id, region, scrim_date, 
                scrim_time, requirement_type, requirement_value
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (team_name, captain_id, regions, date, time, req_type, req_value))
            conn.commit()

    def get_all_teams(self):
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT team_name, players, captain_id, region FROM teams")
            rows = cursor.fetchall()
            return [
                {
                    "team_name": row[0],
                    "players": json.loads(row[1]),
                    "captain_id": row[2],
                    "region": row[3]
                }
                for row in rows
            ]

    def delete_team(self, team_name, user_id):
        """
        Deletes a team if the user_id matches the captain_id.
        Returns (success, message)
        """
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT captain_id FROM teams WHERE team_name = ?", (team_name,))
            row = cursor.fetchone()
            
            if not row:
                return False, f"Team '{team_name}' not found."
            
            if row[0] != user_id:
                return False, "Only the captain can delete this team."
            
            conn.execute("DELETE FROM teams WHERE team_name = ?", (team_name,))
            conn.commit()
            return True, f"Team '{team_name}' has been deleted."

    def delete_scrim(self, scrim_id, user_id):

        with self.get_connection() as conn:
            cursor = conn.execute("SELECT captain_id, team_name FROM scrims WHERE id = ?", (scrim_id,))
            row = cursor.fetchone()

            if not row:
                return False, "Scrim not found."

            if row[0] != user_id:
                return False, "You can only delete a scrim posted by your team"

            conn.execute("DELETE FROM scrims WHERE id = ?", (scrim_id,))
            conn.commit()
            return True, "Scrim has been deleted."

    def is_player_in_team(self, user_id):
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT players FROM teams")
            rows = cursor.fetchall()
            for row in rows:
                player_ids = json.loads(row[0])
                if user_id in player_ids:
                    return True
        return False

    def get_team_by_captain(self, captain_id):
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT team_name, region FROM teams WHERE captain_id = ?", (captain_id,))
            row = cursor.fetchone()
            if row:
                return {"team_name": row[0], "region": row[1]}
            return None

    def get_all_scrims(self):
        with self.get_connection() as conn:
            cursor = conn.execute("""
                SELECT id, team_name, captain_id, region, scrim_date, 
                       scrim_time, requirement_type, requirement_value 
                FROM scrims
                ORDER BY scrim_date ASC, scrim_time ASC
            """)
            rows = cursor.fetchall()
            return [
                {
                    "id": row[0],
                    "team_name": row[1],
                    "captain_id": row[2],
                    "region": row[3],
                    "scrim_date": row[4],
                    "scrim_time": row[5],
                    "requirement_type": row[6],
                    "requirement_value": row[7]
                }
                for row in rows
            ]

    def get_team_by_name(self, team_name):
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT team_name, players, captain_id, region FROM teams WHERE team_name = ?", (team_name,))
            row = cursor.fetchone()
            if row:
                return {
                    "team_name": row[0],
                    "players": json.loads(row[1]),
                    "captain_id": row[2],
                    "region": row[3]
                }
            return None

    def update_team_members(self, team_name, user_id, action="join"):
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT players, captain_id FROM teams WHERE team_name = ?", (team_name,))
            row = cursor.fetchone()

            if not row:
                return False, "Team not found."

            players = json.loads(row[0])
            captain_id = row[1]

            if action == "join":
                if user_id in players:
                    return False, "Player is already in team."
                if len(players) >= 7:
                    return False, "Team is already full. (Max 7 players)"
                players.append(user_id)
                msg = "You have joined the team."
            elif action == "leave":
                if user_id not in players:
                    return False, "Player is not in the team."
                if user_id == captain_id:
                    return False, "Captains cannot leave. Use /delete_team instead."
                if len(players) == 1:
                    return False, "You are the only person left, please delete the team instead."
                players.remove(user_id)
                msg = "You have left the team."
            else:
                return False, "Invalid action."

            conn.execute("UPDATE teams SET players = ? WHERE team_name = ?", (json.dumps(players), team_name))
            conn.commit()
            
            return True, msg