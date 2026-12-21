package com.alad1nks.startkmp.core.storage.js

import com.alad1nks.startkmp.core.storage.common.AppPreferences
import kotlinx.browser.window
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import org.w3c.dom.Storage
import org.w3c.dom.StorageEvent
import org.w3c.dom.events.Event

internal class AppPreferencesImpl(
    private val storage: () -> Storage = { window.localStorage },
) : AppPreferences {
    private val values = mutableMapOf<String, MutableStateFlow<String?>>()

    private val onStorage: (Event) -> Unit = { event ->
        val change = event as? StorageEvent
        val area = change?.storageArea
        if (area != null && area === runCatching(storage).getOrNull()) {
            // A queued event can be older than a local write. Read the current value, including after clear().
            for ((key, state) in values) {
                if (change.key == null || change.key == key) {
                    runCatching { area.getItem(key) }.onSuccess { state.value = it }
                }
            }
        }
    }

    init {
        window.addEventListener("storage", onStorage)
    }

    fun close() {
        window.removeEventListener("storage", onStorage)
    }

    override fun getString(key: String): Flow<String?> =
        values.getOrPut(key) { MutableStateFlow(runCatching { storage().getItem(key) }.getOrNull()) }

    override fun getBoolean(key: String): Flow<Boolean?> = getString(key).map { it?.toBooleanStrictOrNull() }

    override suspend fun setString(key: String, value: String) = write(key, value)

    override suspend fun setBoolean(key: String, value: Boolean?) = write(key, value?.toString())

    private fun write(key: String, value: String?) {
        // Keep this tab usable when the browser denies access or the quota is exhausted.
        values.getOrPut(key) { MutableStateFlow(null) }.value = value
        try {
            if (value == null) storage().removeItem(key) else storage().setItem(key, value)
        } catch (_: Throwable) {
            // Access to localStorage itself can throw. Try again on the next change.
        }
    }
}
