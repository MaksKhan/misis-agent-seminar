# Запуск семинара

Нужны Git и Python 3.14. Команды рассчитаны на Bash или Zsh в macOS и Linux.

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

## 3. Сохранить токен Kaggle

Нажми **Generate New Token** в настройках Kaggle. Выполни команду, вставь токен и нажми Enter. [Настройки API Kaggle](https://www.kaggle.com/settings/api)

```bash
seminar-setup
```

Команда сохранит токен в `~/.kaggle/access_token`. Ввести его достаточно один раз.

## 4. Открыть ноутбук

**В VS Code** установи расширение Jupyter, открой [seminar.ipynb](notebooks/seminar.ipynb) и выбери ядро Python из `.venv`. [Инструкция VS Code](https://code.visualstudio.com/docs/datascience/jupyter-notebooks)

**В JupyterLab** выполни в папке проекта:

```bash
./scripts/open_seminar.sh
```

Открой ссылку из терминала. В обоих редакторах выполняй ячейки сверху вниз.
