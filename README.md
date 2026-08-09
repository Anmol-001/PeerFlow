# PeerFlow

A modern desktop peer-to-peer LAN file sharing and messaging application.

PeerFlow is inspired by classic peer-to-peer applications, aiming to provide a far simpler and easy to navigate user experience for high performance file sharing. It provides a lightweight application that's easy to deploy and use on local area networks, perfect for ad-hoc file transfers and communication over office or college networks.

## Features

* **Peer discovery**: Instantly see who else is online and running PeerFlow on your network.
* **LAN file search**: Search the entire network for specific files and directories without needing to know who has them.
* **P2P file transfer**: Make direct peer-to-peer connections with the owner of a file to begin downloading.
* **Resumable downloads**: If you go offline, PeerFlow saves your progress so you can resume downloads in your next session.
* **File integrity verification**: PeerFlow calculates the hash of received data and performs integrity checks to ensure large files aren't corrupted during transfer.
* **Peer-to-peer messaging**: Send fast, direct private messages to other peers on the network.
* **Network presence**: Monitor global network activity and online users dynamically.
* **Transfer monitoring**: Manage active, paused, and completed transfers via a central dashboard.
* **Shared folders**: Explicitly share directories of your choice so they can be securely indexed for other users.
* **Modern desktop UI**: Built using a modern PyQt5 application shell for clean and fast navigation.

## Architecture

PeerFlow operates on a Hybrid P2P Architecture that balances centralized coordination with decentralized data transfer.

```mermaid
graph TD
    Server[PeerFlow Server]

    ClientA[PeerFlow Client A]
    ClientB[PeerFlow Client B]
    ClientC[PeerFlow Client C]

    %% Control Plane
    ClientA -->|Registration / Search / Presence| Server
    ClientB -->|Registration / Search / Presence| Server
    ClientC -->|Registration / Search / Presence| Server

    %% Data Plane
    ClientA <-->|P2P Files / Messages| ClientB
    ClientA <-->|P2P Files / Messages| ClientC
    ClientB <-->|P2P Files / Messages| ClientC
```

### Client ↔ Server (Control Plane)
The central server acts as a coordinator, managing:
* **Registration**: Handling client logins and mapping usernames to IPs.
* **Discovery**: Processing heartbeat protocols to keep the online peer list up to date.
* **Metadata**: Indexing shared file hashes and names for global search.

*Note: The central server coordinates peers but does not carry the actual file payload or message content.*

### Client ↔ Client (Data Plane)
The clients talk directly to one another using raw socket connections for:
* **File transfer**: Negotiating and streaming bytes via a custom protocol.
* **Messaging**: Sending and receiving P2P chat payloads.

## Technology

- **Language**: Python 3.10+
- **Framework**: PyQt5 (GUI)
- **Database**: TinyDB (Server indexing and local metadata storage)
- **Networking**: Built-in Python `socket` / `threading` (Custom protocol over TCP)
- **Styling**: SVG-based iconography, programmatic stylesheets

## Running

1. **Install Dependencies**
   Ensure you have created a virtual environment and installed the dependencies:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Start the Server**
   ```bash
   run_server.bat
   ```
   *(Or manually: `python src/server/server.py`)*

3. **Start the Client**
   ```bash
   run_client.bat
   ```
   *(Or manually: `python src/client/app.py`)*

4. **All-in-one execution (Localhost Demo)**
   ```bash
   run_drizzle.bat
   ```

## Testing

PeerFlow maintains a comprehensive functional test suite validating both the P2P engine and UI states.

To run the verification suite, execute:
```bash
python -m unittest discover tests -v
```

Currently, PeerFlow verifies all core layers (Shell, Dashboard, Search, Transfers, Messages, Network) across a suite of **42/42 tests passing**.
