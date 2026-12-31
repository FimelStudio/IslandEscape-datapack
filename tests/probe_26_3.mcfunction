# 仅限空白 GameTest 世界。无玩家，注入四人参数、维修阶段和登机结果。
data modify storage ie_check:verify ran set value 1b
say [IE26] begin
execute if score $game ie.settle_count matches 0 if score $game ie.match_id matches 0.. run say [IE26] load
scoreboard players set $game dev_mode 1
scoreboard players set $game player_count 4
function escape_island:game/start_test
execute if score $game cur_phase matches 1 if score $game in_game matches 1 if score $game ie.ruleset matches 1 run say [IE26] start
scoreboard players operation #first ie.match_id = $game ie.match_id
function escape_island:game/phase_3_repair
execute if score $game cur_phase matches 3 run say [IE26] repair
# 人工创建四座塔，各从 99 进度开始，注入一个维修者的计数，实际结算最后一跳。
summon minecraft:marker ~ ~ ~ {Tags:["marker.signal_tower","ie_check.tower"]}
summon minecraft:marker ~1 ~ ~ {Tags:["marker.signal_tower","ie_check.tower"]}
summon minecraft:marker ~ ~ ~1 {Tags:["marker.signal_tower","ie_check.tower"]}
summon minecraft:marker ~1 ~ ~1 {Tags:["marker.signal_tower","ie_check.tower"]}
scoreboard players set @e[tag=ie_check.tower] signal_local 99
scoreboard players set @e[tag=ie_check.tower] signal_repair_acc 99
scoreboard players set @e[tag=ie_check.tower] signal_players 1
execute as @e[tag=ie_check.tower] at @s run function escape_island:task/signal_tower_repair_tick
execute if score $game signal_progress matches 100 unless entity @e[tag=ie_check.tower,tag=!marker.signal_done] run say [IE26] signal_100
execute if score $game signal_done matches 1 if score $game cur_phase matches 4 if score $game heli_countdown matches 1.. run say [IE26] helicopter
# 模拟班次已到和一人撤离，重复请求终局。
scoreboard players set $game ie.evac_ready 1
scoreboard players set $game escaped_count 1
scoreboard players set $game escape_route 1
function escape_island:game/result/check
function escape_island:game/result/check
execute if score $game ie.settle_count matches 1 if score $game in_game matches 0 if score $game ie.mode matches 0 run say [IE26] single_settle
scoreboard players set $game dev_mode 1
scoreboard players set $game player_count 4
function escape_island:game/start_test
execute if score $game ie.match_id > #first ie.match_id if score $game signal_done matches 0 if score $game cur_phase matches 1 if score $game in_game matches 1 run say [IE26] restart
function escape_island:game/abort
execute if score $game ie.settle_count matches 1 if score $game in_game matches 0 if score $game ie.mode matches 0 run say [IE26] abort
execute store result score #loot ie.test_value run loot spawn ~ ~1 ~ loot escape_island:world/guarantee
execute if score #loot ie.test_value matches 1.. if entity @e[type=minecraft:item] unless entity @e[type=minecraft:item,nbt=!{Item:{components:{"minecraft:custom_data":{}}}}] run say [IE26] loot_tags
# 其余表含空项，允许本次没有掉落。结构和配重由离线测试另验。
loot spawn ~ ~1 ~ loot escape_island:world/keynote
loot spawn ~ ~1 ~ loot escape_island:world/basic_supply
loot spawn ~ ~1 ~ loot escape_island:world/rare_supply
say [IE26] end
