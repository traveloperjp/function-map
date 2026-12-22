@extends('layouts.app')
@section('content')
    {{-- 合計は税込み --}}
    <p>{{ number_format($order->calculateTotal()) }}円</p>
@endsection
