<script lang="ts" setup>

import type { AssistantAnswer, CommandArg } from '@/types/Assistant';

// What the user said, what the assistant did and what it replied
defineProps<{

    said: string,
    time: Date,
    answer?: AssistantAnswer,
    // How long the answer took
    seconds?: number,
    error?: string
}>();

function formatArgs(args: CommandArg[]) {

    return args.length ? `(${args.join(', ')})` : '';
}

</script>

<template>

    <article class="answer-card">

        <div class="answer-head">
            <span class="said">"{{ said || '(nothing heard)' }}"</span>
            <span class="hint">{{ time.toLocaleTimeString() }}<template v-if="seconds !== undefined"> · {{ seconds.toFixed(1) }} s</template></span>
        </div>

        <p v-if="error" class="error-message">{{ error }}</p>

        <template v-if="answer">

            <p class="reply">
                <span v-if="answer.person" class="hint">{{ answer.person }}:</span>
                {{ answer.reply || '(no reply)' }}
            </p>

            <p v-if="answer.actions.length == 0" class="hint">No commands</p>

            <ul v-else class="actions">
                <li v-for="(action, index) in answer.actions" :key="index" :class="{ failed: !action.ran }">
                    <span>{{ action.ran ? '✓' : '✗' }}</span>
                    <span>{{ action.device_name ?? action.device_id ?? '?' }}</span>
                    <span>{{ action.command }} {{ formatArgs(action.args) }}</span>
                </li>
            </ul>

        </template>

        <slot></slot>

    </article>

</template>

<style lang="scss" scoped>
.answer-card {

    display: flex;
    flex-direction: column;
    gap: 6px;

    padding: 10px 12px;
    border-radius: 8px;

    background-color: var(--surface-light);

    p {
        margin: 0px;
    }
}

.answer-head {

    display: flex;
    justify-content: space-between;
    gap: 8px;
}

.said {

    color: var(--text-h3);
}

.hint {

    color: var(--text-placeholder);
}

.error-message {

    color: var(--text-error);
}

.actions {

    display: flex;
    flex-direction: column;
    gap: 4px;

    margin: 0px;
    padding: 0px;
    list-style: none;

    li {
        display: flex;
        gap: 10px;
    }

    li.failed {
        color: var(--text-error);
    }
}
</style>
