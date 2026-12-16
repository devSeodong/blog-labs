import tensorflow as tf
from tensorflow.keras import layers
tf.keras.utils.set_random_seed(42)

(x_train, y_train), (x_test, y_test) = tf.keras.datasets.mnist.load_data()
x_train, x_test = x_train[..., None] / 255.0, x_test[..., None] / 255.0   # (60000, 28, 28, 1)

model = tf.keras.Sequential([
    tf.keras.Input((28, 28, 1)),
    layers.Conv2D(8, 5, activation="relu"),    # 5x5 필터 8개 → 특징 맵 8장
    layers.MaxPool2D(2),                       # 2x2 최대 풀링
    layers.Conv2D(16, 3, activation="relu"),   # 3x3 필터 16개
    layers.MaxPool2D(2),
    layers.Flatten(),
    layers.Dense(10, activation="softmax"),    # 0~9 중 하나
])
model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])

print("학습할 숫자(가중치):", model.count_params())
print(f"학습 전 정답률: {model.evaluate(x_test, y_test, verbose=0)[1]:.1%}")
model.fit(x_train, y_train, batch_size=128, epochs=2, verbose=0)   # 6만 장을 두 번
print(f"학습 후 정답률: {model.evaluate(x_test, y_test, verbose=0)[1]:.1%}")
