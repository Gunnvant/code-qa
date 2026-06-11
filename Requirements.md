## Code understanding agent

### Requirements
- The agent should be able to use small language model qwen3.5 4b Q4 or Gemma 4 e2b q4.
- The primary task is to be able to query on a repository and have responses back.
- The queries would be simple queries related to repo understanding such as where a particular functionality is implemented
- There is **no** expectation from the agent to generate code.
- For the initial version I should be able to run it as a chat application.
- I prefer to use python and uv as package manager.
- The model serving will happen via llama.cpp, the user will be responsible for starting the server with desired model and providing the model serving endpoint details to agent application.
- You can assume that universal ctags are installed on the user's machine and are free to create tools using that.
