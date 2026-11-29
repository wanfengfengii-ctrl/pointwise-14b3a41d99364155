# 社区皮影剧场固定档值班台

排练带班人记录两台的逐档实测亮度，舞监校样并发行一对固定补光单。甲乙台员分别装单，在总台停机时仍可办理亮幕和熄幕。舞监收回双台原执，下一班凭终场号查阅。

## 启动

使用 Python 3.11 标准库。在项目目录初始化样例，再分别启动三个值班网页。服务均监听本机环回地址。三个库文件保留各自的业务状态。

```sh
python3 -B -m issue.main seed --db control.sqlite
python3 -B -m issue.main serve --db control.sqlite --port 8000
python3 -B -m projection.desk --db lamp-a.sqlite --side A --station lamp-a --port 8001
python3 -B -m projection.desk --db lamp-b.sqlite --side B --station lamp-b --port 8002
```

总台在 `127.0.0.1:8000`，甲乙台在 `127.0.0.1:8001` 和 `127.0.0.1:8002`。同一台库重开时沿用原台别和身份。示例场号为 `evening`，再次导入样例会报告已经导入并保留人工更正。实显与设备动作由台库记录。原单和原执在本机值班网页之间复制交接，请使用对应台位页面导出的原件。

## 一场演出

1. 在总台排练页打开 `evening`。幕布目标为 8–12 格。甲档 1、2 实测 3、4 格，乙档 1、2 实测 4、9 格。档号用来识别档位，亮度格才参与求和。没有实测的档不参加计算，有实测出处的零格参与计算。
2. 生成校样，按甲档、乙档排序得到甲 1 乙 2（12 格）、甲 2 乙 1（8 格）。从校样选定一对，核对两侧读数出处后签发。签发时若排练出处已变，重新校样。每次成功签发冻结一个明确的发行号，后续凭该号选择原单和办理终场。
3. 按发行号分别领取甲乙原单。把每张原单的 JSON 复制到对应台员网页的装单框。两台可在无总台连接时分别亮幕、熄幕。为每次首次操作填写本台自己的操作号。遇到失答时，用原号和原参数重办，或在本台值班页按原号查执。
4. 将两台各自的亮幕、熄幕原执复制回总台的对应场次、发行。回交顺序不限，页面会列出欠项。齐备后封场，记下终场号。服务用相同库重开后仍可凭号回查冻结的实档和逐台原据。

## HTTP 接口

浏览器默认接收 HTML。程序可发送 `Accept: application/json` 获取对应 JSON，POST 支持 `application/json` 和 `application/x-www-form-urlencoded`。表单中的原单和原执是 JSON 文本，JSON 请求也可直接提供相应对象。表单的整数栏接受十进制整数，JSON 整数栏使用数字。

| 入口 | 方法和参数 |
| --- | --- |
| `/rehearsal` | GET 可带 `show_id`。POST 带 `show_id`、`action`。`register` 带 `lower, upper, station_a, station_b`，`target` 带 `lower, upper`，`positions` 带 `station_a, station_b`，`reading` 带 `side, gear, brightness`。台位绑定更正后，换入的台位须重新采样。 |
| `/proof` | POST `show_id` 生成校样。GET `proof_id` 查所见校样及选定项。 |
| `/proof/select` | POST `proof_id, gear_a, gear_b`。 |
| `/issue` | POST `show_id, proof_id`。GET `edition_id` 查冻结版。 |
| `/issue/ticket` | POST `edition_id, side` 领取并取回该侧原单。`side` 为 `A` 或 `B`。 |
| `/load` | 台端 POST `ticket` 装单。 |
| `/output` | 台端 GET `ticket_id` 查装单及实显。 |
| `/action` | 台端 POST `ticket_id, operation_id, action`，`action` 为 `light` 或 `off`。 |
| `/receipt` | 台端 GET `operation_id` 查原执。 |
| `/closeout` | GET `show_id, edition_id` 查实收、欠项和冲突。 |
| `/closeout/return` | POST `show_id, edition_id, receipt`。 |
| `/closeout/seal` | POST `show_id, edition_id`。 |
| `/reports` | GET `report_id` 查终场件。 |

错误状态为 422（输入或候选不合法）、409（输入截面过期、装单或动作冲突、终场归属或证据冲突、欠件）、404（查无原号）。封场欠件的响应包含 `missing`，同台先亮后熄以实办序号裁决。

## 回归和演示

```sh
python3 -B check_project.py
python3 -B -m tests.test_workflow
```

回归入口由控制台物化。演示使用临时数据库和环回端口，实际经过校样、发行、双台离线亮熄、回交及终场查阅，断言失败时退出非零。
