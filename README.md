Title: README.md
Author: Chuka Nwokike (7934242)
Course: COMP 3010
Assignment: 2
Term: Fall 2025

--------------------------------------------------------------
FILES
------------------------------------------------------------
server.py - Multi-threaded API web server that handles client requests for static files and API routes(login, session messages).
script.js - Client-side logic for user registration, login as well as message posting, deleting, filtering, polling.  
index.html - Web client for user interaction.
README.md - Instructions and documentation.  

------------------------------------------------------------
HOW TO RUN
------------------------------------------------------------
1. Start the web server by entering this in the terminal:  
  python3 server.py <databse_instance>

  Examples:  
  python3 server.py hawk.cs.umanitoba.ca
  python3 server.py falcon.cs.umanitoba.ca
  python3 server.py cormorant.cs.umanitoba.ca
  python3 server.py nuthatch.cs.umanitoba.ca

  The server connects to the database instance on port 50042 and listens for client requests on port 8080.  

2. Access the web client in your browser using the same host where the server is running.  
  - If server is running on your own machine: http://localhost:8080  
  - If server is running on an aviary machine: http://<hostname>.cs.umanitoba.ca:8080  
      Example: http://owl.cs.umanitoba.ca:8080  

3. Register and/or log in from the web client.  
  After logging in, you can post messages, delete your own, apply filters, or clear filters. 

4. Finally, if you want to terminate server, Ctrl + C in the temrinal

------------------------------------------------------------
2 BONUSES COMPLETED
------------------------------------------------------------
1. GET /api/messages?last=n (Returns the n most recent messages).  
2. DELETE /api/messages/<id> (Allows users to delete only their own messages).  

------------------------------------------------------------
ODDITIES IN PROGRESS
------------------------------------------------------------ 
- Considered input sanitizion to prevent HTML injection but realized that it is out-of-scope.
- Considered using Callback in JavaScript but chose Promises instead for cleaner structure and error handling.
- Used a 2-second JavaScript polling interval instead of 1-second to reduce load while keeping real-time responsiveness.