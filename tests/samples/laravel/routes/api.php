<?php

use App\Http\Controllers\OrderApiController;
use Illuminate\Support\Facades\Route;

Route::apiResource('orders', OrderApiController::class)->only(['index', 'destroy']);
