@extends('layouts.app')

@section('content')
    @foreach ($orders as $order)
        <x-order-card :order="$order" />
    @endforeach
    <form method="post" action="{{ route('orders.store') }}">@csrf</form>
@endsection
