                          +----------------------+
                          |   Desktop GUI (Tauri)|
                          +----------+-----------+
                                     |
                                     v
+-------------+    REST/gRPC   +------------------+    spawn    +----------------+
|  VS Code    |--------------->|  Router Service  |------------->| Worker Manager |
|  Extension  |                | (Supervisor)     |<-------------| (pooling)      |
+-------------+                +---+---+---+------+             +---+------------+
                                     |   |                           |
                                     |   |                           v
                                     |   |                    +--------------+
                                     |   |  Query/Index       | Worker Proc  |
                                     |   +------------------->| (1.3B/3B)    |
                                     |                        | + Inference  |
                                     |                        +------+-------+
                                     |                               |
                                     |                               v
                                     |                        +--------------+
                                     |                        | Inference    |
                                     |                        | Engine       |
                                     |                        | (LocalAI/llama)|
                                     |                        +------^-------+
                                     |                               |
                                     v                               |
+-----------------+    retrieve      +-----------------+             |
| Vector DB /     |<-----------------| Retriever       |-------------+
| Document Index  |                  +-----------------+   artifacts
+-----------------+                         ^
                                            |
                                     +------v-------+
                                     | Indexer/     |
                                     | Chunker/Emb  |
                                     +--------------+

(Executor / Sandbox)
+-------------------------+
| Docker Sandbox Runner   |
| - run tests, scripts    |
+-----------+-------------+
            ^
            |
     artifacts / commands
            |
       Router / Worker

-------------------------------------------------------------------------
Ilustrasi Diagram ASCII Tray Notification. 

[Worker] --status--> [Router] --event--> [Tray] --icon--> [User]
   |                                 |
   |----task done------------------->|
   |                                 |
   |--permission req--> [Router] --> [Tray] --> [User Action]


🏗️ Arsitektur Final Event-Driven

                +--------------------+
                | Router (Event Hub) |
                |--------------------|
                | - Manage workers   |
                | - Policy/permission|
                | - Emit events      |
                +--------------------+
                   ^       ^       ^
         status----|       |       |---status
                   |       |---logs
                   |---permission requests
                   |---task completed
                   v       v       v
+---------+   +---------+   +-----------------+
| Tray UI |   | VS Code |   | Dashboard (Web) |
| (notif) |   | Plugin  |   |  or Desktop GUI |
+---------+   +---------+   +-----------------+


📡 Skema Komunikasi (contoh JSON payload)
1. Status update :
{
  "type": "status",
  "component": "worker-2",
  "state": "running",
  "cpu": 12.4,
  "gpu": 35.7
}
2. Task completed :
{
  "type": "task_result",
  "worker": "worker-1",
  "task_id": "abc123",
  "status": "success",
  "output": "summary.txt"
}

3. Permission request
{
  "type": "permission_request",
  "worker": "worker-3",
  "request_id": "perm_456",
  "action": "file_access",
  "path": "/home/user/data.csv"
}

4. Permission response (Tray → Router)

{
  "type": "permission_response",
  "request_id": "perm_456",
  "decision": "allow"
};