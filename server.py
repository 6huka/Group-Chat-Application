"""
Title: server.py
Author: Chuka Nwokike (7934242)
Course: COMP 3010
Assignment: 2
Term: Fall 2025
"""


import socket
import sys
import os
import uuid      # unique ID stuff
import json
import time      # for timeouts
import threading


# ----------------------------------------------------------------------
# Server state
# ----------------------------------------------------------------------
sessions = {}      # Active user sessions (sid -> username)
sessionsLock = threading.Lock() # Lock for sessions dictionary
dbLock = threading.Lock() # Lock for database access
DB_HOST = ""       # Database instance
DB_PORT = 50042    # Port for Database instance


# ----------------------------------------------------------------------
# Helper functions
# ----------------------------------------------------------------------
# Generate unique session ID
def getUniqueId():
    return str(uuid.uuid4())


# Map status code to status phrase
def getHttpStatus(code):
    reasons = {
        200: "OK", 201: "Created", 204: "No Content", 400: "Bad Request", 401: "Unauthorized",
        403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed", 500: "Internal Server Error"
    }
    return reasons.get(code, "Unknown Http Code")


# Infer MIME type from file extension
def getContentType(path):
    path = path.lower()
    if path.endswith(".html"):
        return "text/html; charset=utf-8"
    if path.endswith(".js"):   
        return "application/javascript; charset=utf-8"
    if path.endswith(".css"):  
        return "text/css; charset=utf-8"
    if path.endswith(".jpg") or path.endswith(".jpeg"):
        return "image/jpeg"
    if path.endswith(".png"):  
        return "image/png"
    return "application/octet-stream"


# Parse raw header lines to dictionary
def parseHeaders(headersList):
    headersDict = {}
    for header in headersList:
        if ":" in header:
            key, value = header.split(":", 1)
            headersDict[key.strip().lower()] = value.strip()
    return headersDict


# Extract "sid" cookie value from headers
def getCookieSeshID(headers):
    if "cookie" not in headers:
        return None
    cookies = headers["cookie"].split(";")
    for cookie in cookies:
        cookie = cookie.strip()
        if cookie.startswith("sid="):
            return cookie[4:]     
    return None


# Send HTTP response (used for both files and JSON)
def sendResponse(connection, httpCode, contentType, body, cookies=None):
    if body is None:
        body = b""  
    httpStatus = getHttpStatus(httpCode)
    headers = "HTTP/1.1 " + str(httpCode) + " " + httpStatus + "\r\n"
    headers += "Content-Type: " + contentType + "\r\n" 
    headers += "Content-Length: " + str(len(body)) + "\r\n"
    headers += "Connection: close\r\n"
    headers += "Cache-Control: no-store\r\n"
    if cookies is not None:
        for cookie in cookies:
            headers += "Set-Cookie: " + cookie + "\r\n"          
    headers += "\r\n"
    connection.sendall(headers.encode("utf-8"))
    connection.sendall(body)


# Wrapper for sending JSON
def sendJson(connection, httpCode, pythonObj, cookies=None):
    jsonBody = json.dumps(pythonObj).encode("utf-8")
    jsonContentType = "application/json; charset=utf-8"
    sendResponse(connection, httpCode, jsonContentType, jsonBody, cookies)


# Serve a static file (HTML, JS, CSS, images)    
def serveFile(connection, fileName):
    if not os.path.exists(fileName):
        return sendResponse(connection, 404, "text/plain; charset=utf-8", b"Not Found")
    try:
        file = open(fileName, "rb")
        body = file.read()
        file.close()
    except Exception:
        return sendResponse(connection, 500, "text/plain; charset=utf-8", b"Read error")
    contentType = getContentType(fileName)
    return sendResponse(connection, 200, contentType, body)


# ----------------------------------------------------------------------
# Serves /api/session paths
# ----------------------------------------------------------------------
def serveApiSession(connection, httpMethod, headers):
    # Check if logged in
    sid = getCookieSeshID(headers)
    if httpMethod == "GET":
        if sid is None or sid not in sessions:
            return sendJson(connection, 401, {"error": "Not logged in"})
        return sendJson(connection, 200, {"user": sessions[sid]})
    
    return sendJson(connection, 405, {"error": "Method Not Allowed"})
    
# ----------------------------------------------------------------------
# Serves /api/login paths 
# ----------------------------------------------------------------------
def serveApiLogin(connection, httpMethod, headers, body):
    sid = getCookieSeshID(headers)
    # Login
    if httpMethod == "POST":
        # Parse body
        try:
            parsedBody = json.loads(body.decode())
        except Exception:
            return sendJson(connection, 400, {"error": "Invalid JSON"})
        
        # Extract credentials
        user = parsedBody.get("user")
        password = parsedBody.get("pass")
        if not user or not password:
            return sendJson(connection, 400, {"error": "Missing credentials"})
        
        #  Ask DB for user record
        try:
            dbApiResponse = contactDbApi({"method": "GetUser", "user": user})
        except Exception:
            return sendJson(connection, 500, {"error": "Login error from DB"})
        if dbApiResponse.get("status") != 0:
            dbErrorMsg = dbApiResponse.get("error", "DB API non-zero status error")
            return sendJson(connection, 500, {"error": dbErrorMsg})
        dbUser = dbApiResponse.get("user", {})
        if dbUser.get("pass") != password:
            return sendJson(connection, 401, {"error": "Invalid credentials"})

        # Create new session and set cookie
        sid = getUniqueId()
        with sessionsLock:
            sessions[sid] = user
        cookie = "sid=" + sid + "; HttpOnly; Path=/"
        return sendJson(connection, 200, {"user": user}, [cookie])

    # Logout
    if httpMethod == "DELETE":
        # Invalidate session
        with sessionsLock:
            if sid in sessions:
                del sessions[sid]
        cookie = "sid=; HttpOnly; Path=/; Max-Age=0"
        return sendJson(connection, 200, {"message": "Logged out"}, [cookie])

    # Create new user
    if httpMethod == "CREATE":
        # Parse body
        try:
            data = json.loads(body.decode())
        except Exception:
            return sendJson(connection, 400, {"error": "Invalid JSON"})

        # Extract credentials
        user = data.get("user")
        password = data.get("pass")
        if not user or not password:
            return sendJson(connection, 400, {"error": "Missing credentials"})
            
        # Add user to DB
        try:
            dbApiResponse = contactDbApi({"method": "AddUser", "user": user, "pass": password})
        except Exception:
            return sendJson(connection, 500, {"error": "Registration error from DB"})
        if dbApiResponse.get("status") != 0:
            dbErrorMsg = dbApiResponse.get("error", "DB API non-zero status error")
            return sendJson(connection, 500, {"error": dbErrorMsg})

        return sendJson(connection, 201, {"user": user})

    return sendJson(connection, 405, {"error": "Method Not Allowed"})

# ----------------------------------------------------------------------
# Serves /api/messages paths (including 2 BONUSes)
# ----------------------------------------------------------------------
def serveApiMessages(connection, httpMethod, apiPath, last, headers, body):
    # Check if logged in
    sid = getCookieSeshID(headers)
    with sessionsLock:
        if sid not in sessions:
            return sendJson(connection, 401, {"error": "Not logged in"})
    user = sessions[sid]

    # GET /api/messages or (BONUS) GET /api/messages?last=id
    if httpMethod == "GET":
        # Get all messages
        try:
            dbApiResponse = contactDbApi({"method": "GetMessages"})
        except Exception:
            return sendJson(connection, 500, {"error": "Get message error from DB"})
        if dbApiResponse.get("status") != 0:
            dbErrorMsg = dbApiResponse.get("error", "DB API non-zero status error")
            return sendJson(connection, 500, {"error": dbErrorMsg})
        
        # Filter messages based on "last" parameter
        dbMessages = dbApiResponse.get("msgs", [])
        if last and last.startswith("last="):
            try:
                n = int(last.split("=", 1)[1])
                if n > 0:
                    dbMessages = dbMessages[-n:]
            except Exception:
                return sendJson(connection, 400, {"error": "Invalid 'last' parameter"})

        return sendJson(connection, 200, {"msgs": dbMessages})

    # POST /api/messages
    if httpMethod == "POST":
        # Parse body
        try:
            parsedBody = json.loads(body.decode())
        except Exception:
            return sendJson(connection, 400, {"error": "Invalid JSON"})
        message = parsedBody.get("msg")
        if not message:
            return sendJson(connection, 400, {"error": "Empty"})

        # Post new message
        try:
            dbApiResponse = contactDbApi({"method": "NewMessage", "author": user, "msg": message})
        except Exception:
            return sendJson(connection, 500, {"error": "Post message error from DB"})
        if dbApiResponse.get("status") != 0:
            dbErrorMsg = dbApiResponse.get("error", "DB API non-zero status error")
            return sendJson(connection, 500, {"error": dbErrorMsg})
        
        return sendJson(connection, 201, {"id": dbApiResponse.get("id")})

    # (BONUS) DELETE /api/messages/<id>
    if httpMethod == "DELETE":
        # Parse message ID from path
        try:
            messageId = int(apiPath.split("/")[-1])
        except Exception:
            return sendJson(connection, 400, {"error": "Bad ID"})

        # Get all messages
        try:
            dbApiResponse = contactDbApi({"method": "GetMessages"})
        except Exception:
            return sendJson(connection, 500, {"error": "Get message error from DB"})
        if dbApiResponse.get("status") != 0:
            dbErrorMsg = dbApiResponse.get("error", "DB API non-zero status error")
            return sendJson(connection, 500, {"error": dbErrorMsg})

        # Find message to delete
        messages = dbApiResponse.get("msgs", [])
        msgToDelete = None
        for message in messages:
            if message.get("id") == messageId:
                msgToDelete = message
                break
        if msgToDelete is None:
            return sendJson(connection, 404, {"error": "Not found"})
        if msgToDelete.get("author") != user: # only author can delete
            return sendJson(connection, 403, {"error": "Forbidden"})

        # Delete message
        try:
            dbApiResponse = contactDbApi({"method": "DeleteMessage", "id": messageId})
        except Exception:
            return sendJson(connection, 500, {"error": "Delete message error from DB"})
        if dbApiResponse.get("status") != 0:
            dbErrorMsg = dbApiResponse.get("error", "DB API non-zero status error")
            return sendJson(connection, 500, {"error": dbErrorMsg})

        return sendJson(connection, 200, {})
    
    # Method not allowed
    return sendJson(connection, 405, {"error": "Method Not Allowed"})

# ----------------------------------------------------------------------
# Client Request handling
# ----------------------------------------------------------------------
def handleClientRequests(connection, root):
    # Read HTTP request
    try:
        buffer = b""
        while b"\r\n\r\n" not in buffer:
            recvBytes = connection.recv(4096)
            if not recvBytes:
                break
            buffer += recvBytes
        if b"\r\n\r\n" not in buffer:
            return sendJson(connection, 400, {"error": "Bad Request"})
        requestAndHeader, body = buffer.split(b"\r\n\r\n", 1)
        lines = requestAndHeader.decode().split("\r\n")

        # Parse request line
        try:
            httpMethod, path = lines[0].split(" ", 2)[:2]
        except Exception:
            return sendJson(connection, 400, {"error": "Bad Request"})

        # Parse headers
        headers = parseHeaders(lines[1:])
        try:
            contentLength = int(headers["content-length"])
        except Exception:
            contentLength = 0
        while len(body) < contentLength:
            content = connection.recv(4096)
            if not content:
                break
            body += content

        # Parse query parameters
        qMarkPos = path.find("?")
        if qMarkPos == -1:
            limit = ""
        else:
            limit = path[qMarkPos+1:]
            path = path[:qMarkPos]

        # Route request
        if path == "/api/session":
            return serveApiSession(connection, httpMethod, headers)
        if path == "/api/login":
            return serveApiLogin(connection, httpMethod, headers, body)
        if path.startswith("/api/messages"):
            return serveApiMessages(connection, httpMethod, path, limit, headers, body)
        if path == "/":
            filePath = os.path.join(root, "index.html")
        else:
            filePath = os.path.join(root, path.lstrip("/"))
        return serveFile(connection, filePath)

    # Handle unexpected errors
    except Exception as e:
        error = {"error": "Internal Server error: " + str(e)}
        if "path" in locals() and path.startswith("/api/"):
            try:
                sendJson(connection, 500, error)
            except BrokenPipeError:
                pass  # client disconnected
        else:
            try:
                sendResponse(connection, 500, "text/plain; charset=utf-8", str(error).encode("utf-8"))
            except BrokenPipeError:
                pass

    # Clean up
    finally:
        try:
            connection.close()
        except Exception:
            pass


# ----------------------------------------------------------------------
# Part 2: Communicate with DB over TCP
# ----------------------------------------------------------------------
def contactDbApi(request):
    jsonRequest = json.dumps(request).encode("utf-8")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Connect to DB server
    try:
        sock.connect((DB_HOST, DB_PORT))
        sock.sendall(len(jsonRequest).to_bytes(4, "big"))
        sock.sendall(jsonRequest)

        # Read JSON response header
        header = b""
        while len(header) < 4:
            bytes = sock.recv(4 - len(header))
            if not bytes:
                raise Exception("Missing Length of JSON header")
            header += bytes
        lengthOfJson = int.from_bytes(header, "big")

        # Read JSON response body
        body = b""
        while len(body) < lengthOfJson:
            bytes = sock.recv(lengthOfJson - len(body))
            if not bytes:
                break
            body += bytes
    finally:
        try:
            sock.close()
        except Exception:
            pass

    # Parse JSON response and handle retry on status 271
    response = json.loads(body.decode("utf-8"))
    if response.get("status") == 271:
        with dbLock:
            time.sleep(1)
            return contactDbApi(request)

    return response

# ----------------------------------------------------------------------
# Start server and accept connections
# ----------------------------------------------------------------------
def startServer(port, root):
    try:
        # Create listening socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", port))
        sock.listen()
        print("Server running ...")
        print("Connected to Database: ", DB_HOST + ":" + str(DB_PORT))
        print(f"Please access website at http://{socket.gethostname()}:8080")

        # Accept connections and start threads
        while True:
            connection, _ = sock.accept()
            thread = threading.Thread(target=handleClientRequests, args=(connection, root))
            thread.daemon = True
            thread.start()

    except Exception as e: # General server error
        print("Server error: ", e)
    except KeyboardInterrupt: # Catch Ctrl-C
        print("Server terminated...")
    finally: # Clean up
        try:
            sock.close()
        except Exception:
            pass


if __name__ == "__main__":
    
    if len(sys.argv) == 2:
        DB_HOST = sys.argv[1]
    else:
        print("No DB host provided, using default: hawk.cs.umanitoba.ca")
        DB_HOST = "hawk.cs.umanitoba.ca"
    startServer(8080, ".")