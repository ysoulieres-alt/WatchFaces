package com.ysoulieres.watchfaceshub

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.wear.remote.interactions.RemoteActivityHelper
import com.google.android.gms.wearable.CapabilityClient
import com.google.android.gms.wearable.MessageClient
import com.google.android.gms.wearable.MessageEvent
import com.google.android.gms.wearable.Node
import com.google.android.gms.wearable.Wearable
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.guava.await
import kotlinx.coroutines.tasks.await
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.DataOutputStream

sealed interface PushUiState {
    data object Idle : PushUiState
    data class Sending(val slug: String, val label: String) : PushUiState
    data class Success(val slug: String, val message: String) : PushUiState
    data class Error(val slug: String, val message: String) : PushUiState
}

data class WatchConnection(
    val connectedNode: Node? = null,
    val hasWatchBridge: Boolean = false,
    val installedPackage: String? = null,
    val checking: Boolean = false,
)

object WearProtocol {
    const val WEAR_CAPABILITY = "watchfaces_hub_wear"
    const val PATH_PUSH_APK = "/watchface/push_apk"
    const val PATH_PUSH_STATUS = "/watchface/push_status"
    const val PATH_OPEN_WATCH_APP = "/watchface/open_app"
}

class WearPushClient(
    private val context: Context,
    private val onStatusReceived: (PushUiState) -> Unit,
) : MessageClient.OnMessageReceivedListener {

    private val nodeClient = Wearable.getNodeClient(context)
    private val capabilityClient = Wearable.getCapabilityClient(context)
    private val channelClient = Wearable.getChannelClient(context)
    private val messageClient = Wearable.getMessageClient(context)
    private val remoteHelper = RemoteActivityHelper(context)

    fun startListening() {
        messageClient.addListener(this)
    }

    fun stopListening() {
        messageClient.removeListener(this)
    }

    override fun onMessageReceived(event: MessageEvent) {
        if (event.path != WearProtocol.PATH_PUSH_STATUS) return
        val json = runCatching { JSONObject(String(event.data, Charsets.UTF_8)) }.getOrNull() ?: return
        val slug = json.optString("slug", "")
        val status = json.optString("status", "")
        val message = json.optString("message", "")
        when (status) {
            "installing" -> onStatusReceived(PushUiState.Sending(slug, message.ifBlank { "Installing on watch…" }))
            "success" -> onStatusReceived(PushUiState.Success(slug, message.ifBlank { "Installed on watch!" }))
            else -> onStatusReceived(PushUiState.Error(slug, message.ifBlank { "Watch installation failed." }))
        }
    }

    suspend fun detectWatch(): WatchConnection = withContext(Dispatchers.IO) {
        runCatching {
            val nodes = nodeClient.connectedNodes.await()
            val capInfo = capabilityClient.getCapability(
                WearProtocol.WEAR_CAPABILITY,
                CapabilityClient.FILTER_REACHABLE,
            ).await()
            val bridgeNode = capInfo.nodes.firstOrNull { it.isNearby } ?: capInfo.nodes.firstOrNull()
            val node = bridgeNode ?: nodes.firstOrNull { it.isNearby } ?: nodes.firstOrNull()
            WatchConnection(
                connectedNode = node,
                hasWatchBridge = bridgeNode != null,
                checking = false,
            )
        }.getOrElse {
            WatchConnection(connectedNode = null, hasWatchBridge = false, checking = false)
        }
    }

    suspend fun pushWatchFace(node: Node, face: WatchFaceItem): Result<Unit> = withContext(Dispatchers.IO) {
        runCatching {
            val meta = JSONObject().apply {
                put("slug", face.slug)
                put("displayName", face.displayName)
                put("packageName", face.packageName)
                put("versionCode", face.versionCode)
                put("versionName", face.versionName)
                put("validationToken", face.validationToken)
                put("sizeBytes", face.sizeBytes)
            }.toString().toByteArray(Charsets.UTF_8)

            val channel = channelClient.openChannel(node.id, WearProtocol.PATH_PUSH_APK).await()
            val outStream = channelClient.getOutputStream(channel).await()
            try {
                DataOutputStream(outStream.buffered()).use { dos ->
                    dos.writeInt(meta.size)
                    dos.write(meta)
                    context.assets.open(face.apkAsset).use { input ->
                        input.copyTo(dos, bufferSize = 32 * 1024)
                    }
                    dos.flush()
                }
            } finally {
                runCatching { channelClient.close(channel).await() }
            }
            Unit
        }
    }

    suspend fun openWatchBridgeOnWatch(node: Node): Result<Unit> = withContext(Dispatchers.IO) {
        runCatching {
            messageClient.sendMessage(node.id, WearProtocol.PATH_OPEN_WATCH_APP, ByteArray(0)).await()
            Unit
        }
    }

    suspend fun openPlayStoreOnWatch(node: Node): Result<Unit> = withContext(Dispatchers.IO) {
        runCatching {
            val intent = Intent(Intent.ACTION_VIEW)
                .addCategory(Intent.CATEGORY_BROWSABLE)
                .setData(Uri.parse("market://details?id=${context.packageName}"))
            remoteHelper.startRemoteActivity(intent, node.id).await()
            Unit
        }
    }
}
