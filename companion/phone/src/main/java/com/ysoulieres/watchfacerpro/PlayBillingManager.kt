package com.ysoulieres.watchfacerpro

import android.app.Activity
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Log
import com.android.billingclient.api.AcknowledgePurchaseParams
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.ProductDetails
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener
import com.android.billingclient.api.QueryProductDetailsParams
import com.android.billingclient.api.QueryPurchasesParams
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlin.math.min

data class BillingUiState(
    val isConnected: Boolean = false,
    val isChecking: Boolean = false,
    val ownedProductIds: Set<String> = emptySet(),
    val pendingProductIds: Set<String> = emptySet(),
    val productPrices: Map<String, String> = emptyMap(),
    val statusMessage: String? = null,
    val errorMessage: String? = null,
)

/**
 * Google Play Billing Library 9.2.1 manager for non-consumable watch face purchases.
 *
 * Play Console setup required before real/test purchases work:
 *   1. Create each product ID (e.g. `watchface_aviator_1`) under
 *      Monetize with Play -> Products -> One-time products.
 *   2. Activate a Buy purchase option with pricing and availability.
 *   3. Add License Testers in Play Console -> Settings -> License testing
 *      to test purchases at $0.00 on internal builds.
 */
class PlayBillingManager(
    context: Context,
    private val productIds: List<String>,
) : PurchasesUpdatedListener {

    private val appContext = context.applicationContext
    private val mainHandler = Handler(Looper.getMainLooper())
    private val prefs = appContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    private val productDetailsMap = mutableMapOf<String, ProductDetails>()

    private var reconnectAttempt = 0
    private var isEnded = false

    private val _state = MutableStateFlow(
        BillingUiState(
            ownedProductIds = prefs.getStringSet(KEY_OWNED_PRODUCTS, emptySet()).orEmpty().toSet(),
        ),
    )
    val state: StateFlow<BillingUiState> = _state.asStateFlow()

    private val billingClient: BillingClient = BillingClient.newBuilder(appContext)
        .setListener(this)
        .enablePendingPurchases(
            PendingPurchasesParams.newBuilder()
                .enableOneTimeProducts()
                .build(),
        )
        .enableAutoServiceReconnection()
        .build()

    fun start() {
        isEnded = false
        if (productIds.isEmpty()) {
            _state.update { it.copy(isConnected = true, isChecking = false) }
            return
        }
        connect()
    }

    fun end() {
        isEnded = true
        mainHandler.removeCallbacksAndMessages(null)
        if (billingClient.isReady) {
            billingClient.endConnection()
        }
    }

    fun clearMessages() {
        _state.update { it.copy(statusMessage = null, errorMessage = null) }
    }

    fun restorePurchases() {
        if (!billingClient.isReady) {
            _state.update { it.copy(isChecking = true, statusMessage = "Connecting to Google Play…", errorMessage = null) }
            connect()
            return
        }
        _state.update { it.copy(isChecking = true, statusMessage = "Checking Google Play purchases…", errorMessage = null) }
        queryProductDetails()
        queryOwnedPurchases(showFeedback = true)
    }

    fun launchPurchase(activity: Activity, productId: String): Boolean {
        val details = productDetailsMap[productId]
        if (details == null) {
            _state.update {
                it.copy(
                    errorMessage = "Product '$productId' is not yet active in Google Play Console. " +
                        "Create it under Monetize -> Products -> One-time products, then tap Restore.",
                    statusMessage = null,
                )
            }
            if (billingClient.isReady) {
                queryProductDetails()
            } else {
                connect()
            }
            return false
        }

        val params = BillingFlowParams.newBuilder()
            .setProductDetailsParamsList(
                listOf(
                    BillingFlowParams.ProductDetailsParams.newBuilder()
                        .setProductDetails(details)
                        .build(),
                ),
            )
            .build()

        val result = billingClient.launchBillingFlow(activity, params)
        if (result.responseCode != BillingClient.BillingResponseCode.OK) {
            handleBillingError("Could not launch Google Play checkout", result)
            return false
        }
        return true
    }

    private fun connect() {
        if (isEnded) return
        _state.update { it.copy(isChecking = true) }
        billingClient.startConnection(
            object : BillingClientStateListener {
                override fun onBillingSetupFinished(billingResult: BillingResult) {
                    if (isEnded) return
                    if (billingResult.responseCode == BillingClient.BillingResponseCode.OK) {
                        reconnectAttempt = 0
                        _state.update { it.copy(isConnected = true, errorMessage = null) }
                        queryProductDetails()
                        queryOwnedPurchases(showFeedback = false)
                    } else {
                        _state.update {
                            it.copy(
                                isConnected = false,
                                isChecking = false,
                                errorMessage = describeBillingUnavailable(billingResult),
                            )
                        }
                    }
                }

                override fun onBillingServiceDisconnected() {
                    if (isEnded) return
                    _state.update { it.copy(isConnected = false) }
                    scheduleReconnect()
                }
            },
        )
    }

    private fun scheduleReconnect() {
        val delayMs = min(30_000L, 1_500L * (1L shl min(reconnectAttempt, 4)))
        reconnectAttempt += 1
        mainHandler.postDelayed({
            if (!isEnded && !billingClient.isReady) {
                connect()
            }
        }, delayMs)
    }

    private fun queryProductDetails() {
        if (productIds.isEmpty()) return
        val products = productIds.distinct().map { id ->
            QueryProductDetailsParams.Product.newBuilder()
                .setProductId(id)
                .setProductType(BillingClient.ProductType.INAPP)
                .build()
        }
        val params = QueryProductDetailsParams.newBuilder()
            .setProductList(products)
            .build()

        billingClient.queryProductDetailsAsync(params) { billingResult, queryProductDetailsResult ->
            if (billingResult.responseCode != BillingClient.BillingResponseCode.OK) {
                Log.w(TAG, "queryProductDetailsAsync failed: ${billingResult.debugMessage}")
                return@queryProductDetailsAsync
            }

            val prices = mutableMapOf<String, String>()
            queryProductDetailsResult.productDetailsList.forEach { details ->
                productDetailsMap[details.productId] = details
                val formatted = details.oneTimePurchaseOfferDetails?.formattedPrice
                if (!formatted.isNullOrBlank()) {
                    prices[details.productId] = formatted
                }
            }
            if (queryProductDetailsResult.unfetchedProductList.isNotEmpty()) {
                Log.i(TAG, "Unfetched products: ${queryProductDetailsResult.unfetchedProductList.map { it.productId }}")
            }
            _state.update { prev ->
                prev.copy(productPrices = prev.productPrices + prices)
            }
        }
    }

    private fun queryOwnedPurchases(showFeedback: Boolean) {
        val params = QueryPurchasesParams.newBuilder()
            .setProductType(BillingClient.ProductType.INAPP)
            .build()

        billingClient.queryPurchasesAsync(params) { billingResult, purchases ->
            if (billingResult.responseCode != BillingClient.BillingResponseCode.OK) {
                // Keep cached owned state on transient errors so paying users are never locked out.
                _state.update { it.copy(isChecking = false) }
                if (showFeedback) {
                    handleBillingError("Could not restore purchases", billingResult)
                }
                return@queryPurchasesAsync
            }
            processPurchases(purchases, fromRestore = showFeedback)
        }
    }

    override fun onPurchasesUpdated(billingResult: BillingResult, purchases: List<Purchase>?) {
        when (billingResult.responseCode) {
            BillingClient.BillingResponseCode.OK -> {
                if (!purchases.isNullOrEmpty()) {
                    processPurchases(purchases, fromRestore = false)
                }
            }
            BillingClient.BillingResponseCode.USER_CANCELED -> {
                _state.update { it.copy(statusMessage = "Purchase canceled.", errorMessage = null) }
            }
            BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED -> {
                _state.update { it.copy(statusMessage = "Already owned — restoring entitlement…", errorMessage = null) }
                queryOwnedPurchases(showFeedback = true)
            }
            else -> handleBillingError("Purchase failed", billingResult)
        }
    }

    private fun processPurchases(purchases: List<Purchase>, fromRestore: Boolean) {
        val newlyOwned = mutableSetOf<String>()
        val pending = mutableSetOf<String>()

        purchases.forEach { purchase ->
            val ids = purchase.productsList.map { it.productId }
            when (purchase.purchaseState) {
                Purchase.PurchaseState.PURCHASED -> {
                    newlyOwned.addAll(ids)
                    if (!purchase.isAcknowledged) {
                        acknowledge(purchase)
                    }
                }
                Purchase.PurchaseState.PENDING -> {
                    pending.addAll(ids)
                }
                else -> Unit
            }
        }

        // Persist authoritative active non-consumable entitlements from Play Billing.
        prefs.edit().putStringSet(KEY_OWNED_PRODUCTS, newlyOwned).apply()

        _state.update { prev ->
            val msg = when {
                fromRestore && newlyOwned.isNotEmpty() -> "Restored ${newlyOwned.size} purchased watch face(s)."
                fromRestore -> "No previous purchases found on this Google account."
                pending.isNotEmpty() -> "Payment pending — your watch face unlocks automatically once confirmed."
                newlyOwned.size > prev.ownedProductIds.size -> "Purchase complete! Ready to push to your watch."
                else -> prev.statusMessage
            }
            prev.copy(
                isChecking = false,
                ownedProductIds = newlyOwned,
                pendingProductIds = pending,
                statusMessage = msg,
                errorMessage = null,
            )
        }
    }

    private fun acknowledge(purchase: Purchase) {
        val params = AcknowledgePurchaseParams.newBuilder()
            .setPurchaseToken(purchase.purchaseToken)
            .build()
        billingClient.acknowledgePurchase(params) { billingResult ->
            if (billingResult.responseCode != BillingClient.BillingResponseCode.OK) {
                Log.w(TAG, "Failed to acknowledge purchase: ${billingResult.debugMessage}")
            }
        }
    }

    private fun handleBillingError(prefix: String, result: BillingResult) {
        val detail = result.debugMessage.takeIf { it.isNotBlank() } ?: "Code ${result.responseCode}"
        _state.update { it.copy(isChecking = false, errorMessage = "$prefix: $detail", statusMessage = null) }
    }

    private fun describeBillingUnavailable(result: BillingResult): String {
        return when (result.responseCode) {
            BillingClient.BillingResponseCode.BILLING_UNAVAILABLE ->
                "Google Play Billing is unavailable on this device. Sign in to Google Play Store to purchase watch faces."
            BillingClient.BillingResponseCode.SERVICE_UNAVAILABLE ->
                "Cannot reach Google Play right now. Check your internet connection."
            else -> "Play Billing unavailable (${result.debugMessage.ifBlank { result.responseCode }})."
        }
    }

    companion object {
        private const val TAG = "PlayBillingManager"
        private const val PREFS_NAME = "watchfacerpro_billing"
        private const val KEY_OWNED_PRODUCTS = "owned_product_ids"
    }
}
