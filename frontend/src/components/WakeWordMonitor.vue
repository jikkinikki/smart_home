<script lang="ts" setup>

import type { WakeWordStatus } from '@/composables/useWakeWord';

// Shows what useWakeWord is doing: the microphone, and a light that turns green when the wake word is heard
defineProps<{

    status: WakeWordStatus,
    errorMessage: string,
    wakeWordError: string,
    wakeWord?: string,
    isWakeWordHeard: boolean,
    microphoneLevel: number
}>();

const emit = defineEmits<{

    retry: []
}>();

const statusTexts: Record<WakeWordStatus, string> = {
    'loading': 'Loading the wake word model…',
    'waiting-for-permission': 'Microphone permission needed, allow it in the browser prompt',
    'permission-denied': 'Microphone permission was denied, allow it in the browser\'s site settings',
    'waiting-for-click': 'Click anywhere to start listening',
    'listening': 'Listening',
    'error': 'Something went wrong'
};

// hey jarvis -> Hey Jarvis
function toDisplayName(phrase: string) {

    return phrase.split(' ').map(word => word[0]?.toUpperCase() + word.slice(1)).join(' ');
}

</script>

<template>

    <div class="wake-word-monitor">

        <div class="status" :class="status">

            <span class="status-dot"></span>
            <span>{{ statusTexts[status] }}</span>

        </div>

        <p v-if="status == 'error'" class="error-message">{{ errorMessage }}</p>
        <p v-if="wakeWordError" class="error-message">{{ wakeWordError }}</p>

        <button v-if="status == 'permission-denied' || status == 'error'" class="retry-btn"
            @click="emit('retry')">Try again</button>

        <div class="heard-light" :class="{ heard: isWakeWordHeard }">

            <span v-if="wakeWord" class="heard-light-text">
                {{ isWakeWordHeard ? `Heard "${toDisplayName(wakeWord)}"` : `Say "${toDisplayName(wakeWord)}"` }}
            </span>

        </div>

        <div class="microphone-level">

            <span>Microphone</span>

            <div class="microphone-level-bar">
                <div class="microphone-level-fill" :style="{ width: `${microphoneLevel * 100}%` }"></div>
            </div>

        </div>

    </div>

</template>

<style lang="scss" scoped>
.wake-word-monitor {

    display: flex;
    flex-direction: column;
    gap: 12px;
}

.status {

    display: flex;
    align-items: center;
    gap: 10px;

    .status-dot {

        width: 12px;
        height: 12px;
        border-radius: 50%;

        background-color: var(--surface-lighter);
    }

    &.listening .status-dot {

        background-color: var(--success);
    }

    &.waiting-for-permission .status-dot,
    &.waiting-for-click .status-dot {

        background-color: var(--accent);
    }

    &.permission-denied .status-dot,
    &.error .status-dot {

        background-color: var(--text-error);
    }
}

.error-message {

    color: var(--text-error);
    margin: 0px;
}

.retry-btn {

    align-self: flex-start;
    padding: 8px 16px;
    border-radius: 8px;

    background-color: var(--surface-light);
    cursor: pointer;
}

.heard-light {

    display: flex;
    align-items: center;
    justify-content: center;

    height: 140px;
    border-radius: 16px;
    border: 2px solid var(--border-dark);

    background-color: var(--surface);
    transition: background-color 0.15s, border-color 0.15s;

    .heard-light-text {

        font-size: 1.5rem;
        font-weight: 400;
        text-align: center;
    }

    &.heard {

        border-color: var(--success);
        background-color: var(--success);

        .heard-light-text {

            color: var(--text-on-accent);
        }
    }
}

.microphone-level {

    display: flex;
    align-items: center;
    gap: 10px;

    .microphone-level-bar {

        flex: 1;
        height: 8px;
        border-radius: 4px;
        overflow: hidden;

        background-color: var(--surface-light);
    }

    .microphone-level-fill {

        height: 100%;
        background-color: var(--accent);
    }
}
</style>
