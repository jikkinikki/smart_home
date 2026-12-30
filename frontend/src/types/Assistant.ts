// What the assistant's backend endpoints return (backend/py/api/assistant_command.py)

export type CommandArg = number | boolean | string;

// One argument of a device command, e.g. { name: "brightness", type: "int", min: 0, max: 100 }
export interface CommandParam {

    name: string
    type: 'int' | 'float' | 'bool' | 'str'
    min?: number
    max?: number
    description?: string
}

// A device as the assistant sees it (GET /assistant/home)
export interface AssistantDevice {

    id: string
    name: string
    room: string | null
    state: Record<string, unknown>
    // command name -> its arguments in order
    commands: Record<string, CommandParam[]>
}

// One command the assistant ran, or tried to (also what POST /assistant/run returns)
export interface AssistantAction {

    device_id: string
    device_name: string | null
    command: string
    args: CommandArg[]
    // false if the device or command doesn't exist, the arguments don't fit, or the device isn't connected
    ran: boolean
}

// POST /assistant/command
export interface AssistantAnswer {

    heard: string
    actions: AssistantAction[]
    reply: string
    // Who answered (backend/json/people.json) and their Fish voice
    person: string
    voice: string
}
