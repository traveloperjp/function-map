<?php

namespace App\Http\Controllers;

use App\Http\Requests\StoreOrderRequest;
use App\Models\Order;
use App\Services\OrderService;
use Illuminate\Http\RedirectResponse;
use Illuminate\View\View;

class OrderController extends Controller
{
    public function __construct(private readonly OrderService $orders)
    {
    }

    /**
     * 注文の一覧を表示する。
     */
    public function index(): View
    {
        return view('orders.index', ['orders' => $this->orders->findRecentOrders()]);
    }

    public function show(Order $order): View
    {
        $this->authorizeOwner($order);

        return view('orders.show', compact('order'));
    }

    public function store(StoreOrderRequest $request): RedirectResponse
    {
        $order = $this->orders->placeOrder($request->validated());

        return redirect()->route('orders.show', $order);
    }

    private function authorizeOwner(Order $order): void
    {
        abort_unless($order->isOwnedBy(auth()->id()), 403);
    }
}
