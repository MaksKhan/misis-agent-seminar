# Запуск семинара

Нужны Git и Python 3.14. Команды рассчитаны на Bash или Zsh.

## 1. Скачать репозиторий

```bash
git clone https://github.com/MaksKhan/misis-agent-seminar.git
cd misis-agent-seminar
```

## 2. Создать окружение и установить зависимости

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[classroom,kaggle]'
```

## 3. Ввести токен Kaggle

Нажми **Generate New Token** в настройках Kaggle. Выполни команду, вставь токен и нажми Enter. [Настройки API Kaggle](https://www.kaggle.com/settings/api)

```bash
printf 'Токен Kaggle: ' && read -rs KAGGLE_API_TOKEN && export KAGGLE_API_TOKEN && printf '\n'
```

## 4. Открыть ноутбук

В том же терминале, где ввёл токен, запусти JupyterLab.

```bash
./scripts/open_seminar.sh
```

Открой ссылку из терминала и выполняй ячейки [seminar.ipynb](notebooks/seminar.ipynb) сверху вниз.
