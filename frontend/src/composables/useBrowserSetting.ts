import { onUnmounted, ref, watch, type Ref } from 'vue';

// A setting kept in this browser only (localStorage), e.g. the wake word sensitivity.
// - Saved as JSON under "smart-home.<name>", so it doesn't clash with other apps on the same address
// - Reading never fails: blocked storage (private mode, blocked site data) or a missing or broken value
//   gives the fallback, so a bad value can't break the page
// - Saved on every change, and other open tabs pick the change up right away
const KEY_PREFIX = 'smart-home.';

export function useBrowserSetting<T>(name: string, fallback: T, isValid: (value: unknown) => value is T): Ref<T> {

    const key = KEY_PREFIX + name;
    const setting = ref(read()) as Ref<T>;

    function read(): T {

        try {
            const saved = localStorage.getItem(key);

            if (saved === null)
                return fallback;

            const value: unknown = JSON.parse(saved);
            return isValid(value) ? value : fallback;
        }
        catch {
            return fallback;
        }
    }

    watch(setting, value => {

        try {
            localStorage.setItem(key, JSON.stringify(value));
        }
        catch {
            // Storage is blocked or full: the setting still works until the page is closed
        }
    }, { deep: true });

    // Only fires for changes made in other tabs
    function onOtherTabChange(event: StorageEvent) {

        if (event.key == key)
            setting.value = read();
    }

    window.addEventListener('storage', onOtherTabChange);
    onUnmounted(() => window.removeEventListener('storage', onOtherTabChange));

    return setting;
}
