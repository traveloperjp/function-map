<?php

namespace App\Listeners;

use App\Events\OrderPlaced;
use Illuminate\Support\Facades\Mail;

class SendOrderMail
{
    public function handle(OrderPlaced $event): void
    {
        Mail::raw($this->buildText($event), fn ($message) => $message->to('shop@example.com'));
    }

    private function buildText(OrderPlaced $event): string
    {
        return "合計 {$event->order->calculateTotal()} 円";
    }
}
