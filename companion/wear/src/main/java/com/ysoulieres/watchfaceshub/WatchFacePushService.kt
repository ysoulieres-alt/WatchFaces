package com.ysoulieres.watchfaceshub

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.ParcelFileDescriptor
import android.util.Log
import androidx.core.content.ContextCompat
import androidx.wear.watchfacepush.WatchFacePushManager
import androidx.wear.watchfacepush.WatchFacePushManagerFactory
import com.google.android.gms.wearable.ChannelClient
import com.google.android.gms.wearable.MessageEvent
import com.google.android.gms.wearable.Wearable
import com.google.android.gms.wearable.WearableListenerService
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.tasks.await
import org.json.JSONObject
import java.io.DataInputStream
import java.io.File

object WatchFacePrefs {
    const val PREFS_NAME = "watchfaces_hub_prefs"
    const val KEY_LAST_NAME = "last_name"
    const val KEY_LAST_PKG = "last_pkg"
    const val KEY_LAST_VER = "last_ver"

    const val PERM_SET_ACTIVE = "com.google.wear.permission.SET_PUSHED_WATCH_FACE_AS_ACTIVE"
    const val PATH_PUSH_APK = "/watchface/push_apk"
    const val PATH_PUSH_STATUS = "/watchface/push_status"
    const val PATH_OPEN_WATCH_APP = "/watchface/open_app"
}

class WatchFacePushService : WearableListenerService() {

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onDestroy() {
        serviceScope.cancel()
        super.onDestroy()
    }

    override fun onMessageReceived(messageEvent: MessageEvent) {
        if (messageEvent.path == WatchFacePrefs.PATH_OPEN_WATCH_APP) {
            val intent = Intent(this, MainActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
            }
            startActivity(intent)
        }
    }

    override fun onChannelOpened(channel: ChannelClient.Channel) {
        if (channel.path != WatchFacePrefs.PATH_PUSH_APK) return
        val sourceNodeId = channel.nodeId
        serviceScope.launch {
            var slug = ""
            val tempApk = File(cacheDir, "incoming_watchface.apk")
            try {
                val channelClient = Wearable.getChannelClient(this@WatchFacePushService)
                val inputStream = channelClient.getInputStream(channel).await()
                val metaJson: JSONObject

                DataInputStream(inputStream.buffered()).use { dis ->
                    val metaLen = dis.readInt()
                    require(metaLen in 1..65536) { "Invalid metadata length: $metaLen" }
                    val metaBytes = ByteArray(metaLen)
                    dis.readFully(metaBytes)
                    metaJson = JSONObject(String(metaBytes, Charsets.UTF_8))

                    tempApk.outputStream().buffered().use { out ->
                        dis.copyTo(out, bufferSize = 32 * 1024)
                    }
                }
                runCatching { channelClient.close(channel).await() }

                slug = metaJson.getString("slug")
                val displayName = metaJson.optString("displayName", slug)
                val packageName = metaJson.getString("packageName")
                val versionCode = metaJson.optInt("versionCode", 1)
                val versionName = metaJson.optString("versionName", "1.0.0")
                val token = metaJson.getString("validationToken")

                sendStatus(sourceNodeId, slug, "installing", "Installing $displayName on watch…")
                val resultMsg = installWatchFace(
                    context = this@WatchFacePushService,
                    apkFile = tempApk,
                    token = token,
                    displayName = displayName,
                    packageName = packageName,
                    versionCode = versionCode,
                    versionName = versionName,
                )
                sendStatus(sourceNodeId, slug, "success", resultMsg)
            } catch (e: Exception) {
                Log.e(TAG, "Watch face push failed", e)
                sendStatus(
                    sourceNodeId,
                    slug,
                    "error",
                    e.localizedMessage ?: "Failed to install watch face.",
                )
            } finally {
                tempApk.delete()
            }
        }
    }

    private suspend fun sendStatus(nodeId: String, slug: String, status: String, message: String) {
        val payload = JSONObject().apply {
            put("slug", slug)
            put("status", status)
            put("message", message)
        }.toString().toByteArray(Charsets.UTF_8)
        runCatching {
            Wearable.getMessageClient(this@WatchFacePushService)
                .sendMessage(nodeId, WatchFacePrefs.PATH_PUSH_STATUS, payload)
                .await()
        }
    }

    companion object {
        private const val TAG = "WatchFacePushService"

        suspend fun installWatchFace(
            context: Context,
            apkFile: File,
            token: String,
            displayName: String,
            packageName: String,
            versionCode: Int,
            versionName: String,
        ): String {
            val manager: WatchFacePushManager = WatchFacePushManagerFactory.createWatchFacePushManager(context)
            val listResponse = manager.listWatchFaces()
            val existingSlot = listResponse.installedWatchFaceDetails.firstOrNull()

            // Per official guidance: check isWatchFaceActive() BEFORE updateWatchFace()
            val ownsActiveFace = listResponse.installedWatchFaceDetails.any { slot ->
                runCatching { manager.isWatchFaceActive(slot.packageName) }.getOrDefault(false)
            }

            val slotId: String
            ParcelFileDescriptor.open(apkFile, ParcelFileDescriptor.MODE_READ_ONLY).use { pfd ->
                slotId = if (existingSlot != null) {
                    val updated = manager.updateWatchFace(existingSlot.slotId, pfd, token)
                    updated.slotId
                } else if (listResponse.remainingSlotCount > 0) {
                    val added = manager.addWatchFace(pfd, token)
                    added.slotId
                } else {
                    error("No available Watch Face Push slot on watch.")
                }
            }

            context.getSharedPreferences(WatchFacePrefs.PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(WatchFacePrefs.KEY_LAST_NAME, displayName)
                .putString(WatchFacePrefs.KEY_LAST_PKG, packageName)
                .putString(WatchFacePrefs.KEY_LAST_VER, "$versionName ($versionCode)")
                .apply()

            if (ownsActiveFace) {
                return "$displayName is now active on your watch!"
            }

            val canSetActive = ContextCompat.checkSelfPermission(
                context,
                WatchFacePrefs.PERM_SET_ACTIVE,
            ) == PackageManager.PERMISSION_GRANTED

            if (canSetActive) {
                return runCatching {
                    manager.setWatchFaceAsActive(slotId)
                    "$displayName installed & set as active!"
                }.getOrElse {
                    "$displayName installed! Long-press your watch face picker to select it."
                }
            }

            return "$displayName installed! Open WatchFaces Hub on your watch or long-press the face picker to activate it."
        }
    }
}
