"""
Jupyter Notebook MCP Client - Setup code to run in a Jupyter notebook cell
to enable MCP integration with LLMs
"""

import asyncio
import nest_asyncio
import json
import os
import socket
from IPython.display import display, HTML

# Apply nest_asyncio to allow async code in IPython
nest_asyncio.apply()

def get_free_port(start_port=8765, max_attempts=10):
    """Find available port starting from start_port"""
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('localhost', port))
                return port
        except OSError:
            continue
    raise OSError(f"No free port found in range {start_port}-{start_port + max_attempts}")

# WebSocket server setup for Jupyter integration
def setup_jupyter_mcp_integration(ws_port=None, max_port_attempts=10):
    """
    Set up the Jupyter notebook to work with MCP by:
    1. Starting a WebSocket server in the notebook
    2. Injecting client-side JavaScript to handle WebSocket connections
    3. Providing instructions for connecting the MCP server
    
    Args:
        ws_port: Port for the WebSocket server (None = auto-detect, or specify port)
        max_port_attempts: Maximum number of alternative ports to try if the specified port is busy
    """
    
    # Auto-detect free port if not specified
    if ws_port is None:
        ws_port = get_free_port()
        print(f"Auto-selected port: {ws_port}")
    
    # WebSocket server implementation
    async def ws_handler(websocket):
        """Handle WebSocket connections from clients"""
        global notebook_client, external_clients
        
        try:
            # Initial message to identify client type
            init_msg = await websocket.recv()
            init_data = json.loads(init_msg)
            client_role = init_data.get("role")
            
            if client_role == "notebook":
                notebook_client = websocket
                print("Jupyter client connected")
            else:
                external_clients.add(websocket)
                print("External client connected (likely MCP server)")
            
            async for message in websocket:
                data = json.loads(message)
                
                # Route message based on explicit target field
                target = data.get("target", "all")
                
                # Add source information to outgoing messages if not already present
                if "source" not in data:
                    data["source"] = client_role
                
                if target == "notebook" and notebook_client:
                    await notebook_client.send(json.dumps(data))
                elif target == "external":
                    for client in external_clients:
                        if client != websocket:
                            await client.send(json.dumps(data))
                elif target == "all":
                    # Broadcast to all connected clients
                    for client in list(external_clients) + ([notebook_client] if notebook_client else []):
                        if client != websocket:
                            await client.send(json.dumps(data))
        
        except Exception as e:
            print(f"WebSocket error: {str(e)}")
        
        finally:
            # Clean up when connection is closed
            if websocket == notebook_client:
                notebook_client = None
            elif websocket in external_clients:
                external_clients.remove(websocket)
    
    # Start WebSocket server
    async def start_server(port):
        """Start the WebSocket server"""
        import websockets
        server = await websockets.serve(ws_handler, "localhost", port)
        print(f"WebSocket server: ws://localhost:{port}")
        return server, port
    
    # Read the client.js file
    client_js_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "client.js")
    with open(client_js_path, "r") as f:
        client_js_content = f.read()
    
    # Format with port placeholder
    client_js = f"<script>{client_js_content}</script>".replace("ws://localhost:%s", f"ws://localhost:{ws_port}")
    
    # Initialize global variables
    global notebook_client, external_clients
    notebook_client = None
    external_clients = set()
    
    # Start the WebSocket server
    loop = asyncio.get_event_loop()
    server, actual_port = loop.run_until_complete(start_server(ws_port))
    
    # Add JavaScript to establish WebSocket connection in notebook
    display(HTML(client_js))
    
    # Display setup instructions
    display(HTML(f"""
    <div style="background-color: #f0f0f0; padding: 10px; border-radius: 5px; margin: 10px 0;">
        <h3>Jupyter MCP Integration Setup Complete</h3>
        <p>WebSocket server is running on port {actual_port}</p>
    </div>
    """))
    
    return server, actual_port

# Execute the setup function if run directly
if __name__ == "__main__":
    setup_jupyter_mcp_integration()