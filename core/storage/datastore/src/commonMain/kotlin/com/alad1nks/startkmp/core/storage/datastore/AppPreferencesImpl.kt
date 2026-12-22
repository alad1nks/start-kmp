package com.alad1nks.startkmp.core.storage.datastore

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import com.alad1nks.startkmp.core.storage.common.AppPreferences
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.flow.retryWhen
import okio.IOException

internal class AppPreferencesImpl(
    private val dataStore: DataStore<Preferences>,
) : AppPreferences {
    override fun getString(key: String): Flow<String?> {
        return read(stringPreferencesKey(key))
    }

    override fun getBoolean(key: String): Flow<Boolean?> {
        return read(booleanPreferencesKey(key))
    }

    private inline fun <reified T> read(key: Preferences.Key<T>): Flow<T?> =
        flow {
            var loaded = false
            emitAll(
                dataStore.data
                    .map { it.asMap()[key] as? T }
                    .onEach { loaded = true }
                    .retryWhen { cause, attempt ->
                        if (cause !is IOException) return@retryWhen false
                        // Supply a default on first load, but retain the last good value on later failures.
                        if (!loaded && attempt == 0L) emit(null)
                        delay(250L shl attempt.coerceAtMost(5).toInt())
                        true
                    },
            )
        }

    override suspend fun setString(key: String, value: String) {
        dataStore.edit { preferences ->
            preferences[stringPreferencesKey(key)] = value
        }
    }

    override suspend fun setBoolean(key: String, value: Boolean?) {
        dataStore.edit { preferences ->
            val preference = booleanPreferencesKey(key)
            if (value == null) {
                preferences.remove(preference)
            } else {
                preferences[preference] = value
            }
        }
    }
}
