module Order where

import qualified Data.Map as Map

data Order = Order { name :: String, prices :: [Int] }

-- | 税を足した合計
total :: Order -> Int
total order = sum (map applyTax (prices order))

applyTax :: Int -> Int
applyTax price
  | price < 0 = 0
  | otherwise = price * 110 `div` 100

describe :: Order -> String
describe order = name order ++ formatPrice amount
  where
    amount = total order

formatPrice :: Int -> String
formatPrice price = show price ++ "円"
