(ns shop.order)

(defn- apply-tax [price] (* price 1.1))

(defn total
  "税を足した合計"
  [order]
  (reduce + (map apply-tax (:prices order))))

(defn describe [order]
  (str (:name order) (total order)))
