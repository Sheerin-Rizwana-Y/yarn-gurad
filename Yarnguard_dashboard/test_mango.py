"""
Simple MongoDB Atlas connection test
------------------------------------
This script:
1. Connects to your Atlas cluster using your URI
2. Pings the server to confirm connectivity
3. Inserts a sample document into yarnguard.breaks
4. Reads it back and prints it
"""

from pymongo import MongoClient

# Your Atlas connection string (update if needed)
MONGO_URI = "mongodb+srv://campus_connect_admin:CampusConnect%40104@campusconnect.geirkop.mongodb.net/?appName=CampusConnect"
DB_NAME   = "yarnguard"

def main():
    try:
        # Connect
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        print("✅ Connected to MongoDB Atlas")

        # Select DB and collection
        db = client[DB_NAME]
        breaks = db["breaks"]

        # Insert a sample document
        sample_doc = {
            "zone": 1,
            "real_time": "12:34:56",
            "date": "2026-04-10",
            "downtime_secs": 2.5,
            "display_mins": 2.5,
            "loss_rs": 6.25
        }
        result = breaks.insert_one(sample_doc)
        print(f"✅ Inserted document with _id: {result.inserted_id}")

        # Read back the last 3 documents
        print("📄 Recent documents in 'breaks':")
        for doc in breaks.find().sort("_id", -1).limit(3):
            print(doc)

    except Exception as e:
        print("⚠ Connection or operation failed:", e)

if __name__ == "__main__":
    main()
