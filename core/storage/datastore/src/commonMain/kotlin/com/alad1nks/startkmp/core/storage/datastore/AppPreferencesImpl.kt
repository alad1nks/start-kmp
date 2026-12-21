package com.alad1nks.startkmp.core.storage.datastore

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import com.alad1nks.startkmp.core.storage.common.AppPreferences
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

internal class AppPreferencesImpl(
    private val dataStore: DataStore<Preferences>,
) : AppPreferences {
    override fun getString(key: String): Flow<String?> {
        return dataStore.data.map { preferences ->
            preferences[stringPreferencesKey(key)]
        }
    }

    override fun getBoolean(key: String): Flow<Boolean?> {
        return dataStore.data.map { preferences ->
            preferences[booleanPreferencesKey(key)]
        }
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
